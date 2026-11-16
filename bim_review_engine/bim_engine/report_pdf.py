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
from .messages import EnglishResolver, Msg, join, normalize_locale
from .messages import cat_report_limitations as RPL
from .messages import cat_report_status as RPS
from .messages import cat_report_comparison as RCM
from .messages import cat_report_body as RBD
from .messages import cat_report_cover as RCV
from .messages import cat_report_findings as RFD
from .messages import cat_report_presentation as RPC
from .messages import glossary as GL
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
#: 1.5.42 (EV-15B-3a) can produce the PDF in English: finding text through the
#: stored message index, limitations and execution status from the catalogue, and
#: one notice about findings that still render Icelandic. The Icelandic report text
#: is unchanged.
REPORT_VERSION = "1.5.42"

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

#: English report titles/subtitles, drawing-set statuses and finding-group text
#: (EV-15B-3b). Icelandic keeps reading the ``*_IS`` constants above unchanged.
_REPORT_TITLES_EN = {
    REPORT_KIND_MANAGEMENT: RBD.TITLE_MANAGEMENT,
    REPORT_KIND_DETAILED: RBD.TITLE_DETAILED,
}
_REPORT_SUBTITLES_EN = {
    REPORT_KIND_MANAGEMENT: RBD.SUBTITLE_MANAGEMENT,
    REPORT_KIND_DETAILED: RBD.SUBTITLE_DETAILED,
}
_FILE_STATUS_EN = {
    "extracted": RBD.FILESTATUS_EXTRACTED,
    "alternative_required": RBD.FILESTATUS_ALTERNATIVE_REQUIRED,
    "failed": RBD.FILESTATUS_FAILED,
    "pending": RBD.FILESTATUS_PENDING,
    "processing": RBD.FILESTATUS_PROCESSING,
    "changed": RBD.FILESTATUS_CHANGED,
    "unreadable": RBD.FILESTATUS_UNREADABLE,
}
_GROUP_TITLES_EN = {
    "confirmed": RBD.GROUP_CONFIRMED,
    "investigation": RBD.GROUP_INVESTIGATION,
    "unreviewed": RBD.GROUP_UNREVIEWED,
    "rejected": RBD.GROUP_REJECTED,
    "stale": RBD.GROUP_STALE,
}
_GROUP_NOTES_EN = {
    "confirmed": RBD.GROUP_CONFIRMED_NOTE,
    "investigation": RBD.GROUP_INVESTIGATION_NOTE,
    "unreviewed": RBD.GROUP_UNREVIEWED_NOTE,
    "rejected": RBD.GROUP_REJECTED_NOTE,
    "stale": RBD.GROUP_STALE_NOTE,
}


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
# Localisation (EV-15B-3a)
# ---------------------------------------------------------------------------

#: The finding text fields the contract already resolves to English (EV-15B).
_ENGLISH_FINDING_FIELDS = ("title", "summary", "detail", "uncertainty")


def _locale_of(source) -> str:
    """Report locale from a ReportOptions, a report data mapping or an execution dict."""
    if isinstance(source, str):
        return normalize_locale(source)
    if isinstance(source, ReportOptions):
        return normalize_locale(source.locale)
    if isinstance(source, dict):
        scope = source.get("scope")
        if isinstance(scope, dict) and scope.get("locale"):
            return normalize_locale(scope["locale"])
        if source.get("locale"):
            return normalize_locale(source["locale"])
    return "is"


def _t(source, message: Msg) -> str:
    """Render a catalogue message in the locale of the report surface."""
    return message.render(_locale_of(source))


def _vocab(
    locale: str, mapping: dict, code, icelandic: str,
    english_fallback: str | None = None,
) -> str:
    """One report vocabulary label in ``locale`` (Icelandic stays the source)."""
    if normalize_locale(locale) != "en":
        return icelandic
    factory = mapping.get(str(code or ""))
    if factory is not None:
        return factory().render("en")
    return english_fallback if english_fallback is not None else icelandic


def _report_english_stats(items: list[dict]) -> dict[str, int]:
    """Classify report findings exactly like the contract's ``english_text`` block."""
    complete = partial = 0
    for item in items:
        present = translated = 0
        for name in _ENGLISH_FINDING_FIELDS:
            if item.get(f"{name}_is"):
                present += 1
                translated += 1 if item.get(f"{name}_en") else 0
        if present and translated == present:
            complete += 1
        elif translated:
            partial += 1
    total = len(items)
    return {
        "findings": total,
        "english_complete": complete,
        "english_partial": partial,
        "icelandic_only": total - complete - partial,
    }


def _finding_text(options: ReportOptions, item: dict, name: str) -> str | None:
    """The finding text in the report locale, falling back to the Icelandic text."""
    if normalize_locale(options.locale) == "en" and item.get(f"{name}_en"):
        return item[f"{name}_en"]
    return item.get(f"{name}_is")


def _english_notice(data: dict) -> str | None:
    """One honest line (English mode) about findings shown in Icelandic."""
    if _locale_of(data) != "en":
        return None
    stats = data.get("english_text_included") or {}
    total = int(stats.get("findings") or 0)
    complete = int(stats.get("english_complete") or 0)
    missing = int(stats.get("english_partial") or 0) + int(
        stats.get("icelandic_only") or 0
    )
    if not total or not missing:
        return None
    return _t(
        data,
        RPS.ENGLISH_NOTICE(complete=complete, total=total, missing=missing),
    )


# ---------------------------------------------------------------------------
# Shared presentation labels in the report locale (EV-15B-3b)
# ---------------------------------------------------------------------------

#: Icelandic labels keep coming from ``presentation_is`` (byte-identical output);
#: English comes from the mirrored catalogue, never from a translated string.
_PRESENTATION_IS = {
    "state": presentation_is.comparison_state_label,
    "outcome": presentation_is.comparison_outcome_label,
    "authority": presentation_is.comparison_authority_label,
    "value": presentation_is.comparison_value_label,
    "ctype": presentation_is.comparison_type_label,
    "direction": presentation_is.direction_label,
    "property": presentation_is.property_label,
    "groupnote": presentation_is.comparison_group_note,
}

_GROUP_NOTE_KEY = {
    "equal": "equal",
    "different": "different",
    "notComparable": "notComparable",
    "unresolved": "unresolved",
    "incomplete": "incomplete",
}


def _label(labels: dict, value: str, fallback: str) -> str:
    factory = labels.get(value)
    return factory().render("en") if factory is not None else fallback


def _pres(
    locale: str,
    section: str,
    value=None,
    *,
    measurement: bool = True,
) -> str:
    """One shared presentation label in ``locale`` (``is`` delegates unchanged)."""
    if normalize_locale(locale) != "en":
        if section == "note":
            return presentation_is.comparison_note(value, measurement=measurement)
        return _PRESENTATION_IS[section](value)
    text = "" if value is None else str(value)
    labels = RCM.LABELS[section]
    if section == "state":
        canonical = presentation_is._canonical_state(text) or ""
        if not canonical:
            return labels["unknown"]().render("en")
        return _label(labels, canonical, RCM.STATE_UNKNOWN_CODE(value=text).render("en"))
    if section == "note":
        return _english_comparison_note(text, measurement)
    if section in ("outcome", "authority"):
        if not text:
            return "—"
        return _label(labels, text, text)
    if section == "value":
        if not text or text == "-":
            return "–"
        if text.startswith("project:"):
            return RCM.VALUE_PROJECT(value=text.split(":", 1)[1]).render("en")
        return _label(labels, text, text)
    if section in ("ctype", "property"):
        if not text:
            return "–"
        return _label(labels, text, text)
    if section == "direction":
        if not text:
            return ""
        return _label(labels, text, text)
    # groupnote
    return _label(labels, text, labels["unknown"]().render("en"))


def _english_comparison_note(state: str, measurement: bool) -> str:
    labels = RCM.LABELS["note"]
    if state == "model_claim_unsupported":
        return labels["modelClaim"]().render("en")
    if state == "model_verdict_conflicts_with_evidence":
        return labels["modelConflict"]().render("en")
    if state in ("conflicting_source_observations", "source_conflict"):
        return labels["conflictingSource"]().render("en")
    if state in ("incomplete_or_failed", "evaluation_error"):
        return labels["incompleteFailed"]().render("en")
    group = presentation_is.comparison_group_key(state)
    if group == "equal":
        key = "equal" if measurement else "equalIdentifier"
    elif group == "different":
        key = "different" if measurement else "differentIdentifier"
    else:
        key = _GROUP_NOTE_KEY.get(group, "unknown")
    return _label(labels, key, labels["unknown"]().render("en"))


def _cmp_reason(locale: str, value) -> str:
    """The recorded reason in the report locale (English is catalogue-only)."""
    if normalize_locale(locale) != "en":
        return presentation_is.localize_reason(value)
    if value is None:
        return "—"
    text = str(value).strip()
    if not text:
        return "—"
    factory = RCM.REASON_KEYS.get(text)
    if factory is not None:
        return factory().render("en")
    for pattern, template in RCM.REASON_PATTERNS:
        match = pattern.match(text)
        if match:
            return template(value=match.group(1)).render("en")
    return RCM.REASON_FALLBACK().render("en")


def _cmp_reason_or_none(locale: str, value) -> str | None:
    """Localize only when a faithful mapping exists; otherwise ``None``."""
    if normalize_locale(locale) != "en":
        return presentation_is.localize_reason_or_none(value)
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    factory = RCM.REASON_KEYS.get(text)
    if factory is not None:
        return factory().render("en")
    for pattern, template in RCM.REASON_PATTERNS:
        match = pattern.match(text)
        if match:
            return template(value=match.group(1)).render("en")
    return None


def _cmp_page(locale: str, page_index) -> str:
    if page_index is None:
        return GL.PAGE_UNKNOWN().render(normalize_locale(locale))
    return RCM.SIDE_PAGE(page=int(page_index) + 1).render(normalize_locale(locale))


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
    contract = build_review_contract(
        db, run_id, options.visual_run_id, locale=normalize_locale(options.locale)
    )
    run = contract["run"]
    findings = contract.get("findings", [])
    english_resolver = EnglishResolver(db.conn)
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
            # EV-15B-3a: the same English renderings the contract attaches, resolved
            # through the stored message index (never a fabricated translation).
            "title_en": f.get("title_en") or english_resolver.english(f.get("title_is")),
            "summary_en": f.get("summary_en") or english_resolver.english(f.get("summary_is")),
            "detail_en": f.get("detail_en") or english_resolver.english(f.get("detail_is")),
            "uncertainty_en": f.get("uncertainty_en") or english_resolver.english(
                f.get("uncertainty_is")
            ),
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
    # EV-15B-3a: the contract's own English coverage block, plus the same
    # classification restricted to the findings this report will show.
    data["english_text"] = dict(contract.get("english_text") or {})
    data["english_text_included"] = _report_english_stats(included)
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
    """Localised engineering-gap lines for a failed/incomplete V1 visual pass."""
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
        detail = RPL.V1_DETAIL_TASKS(n=tasks_failed, m=tasks_total)
        if pages_failed:
            detail = join(
                detail, RPL.V1_DETAIL_PAGES_FAILED(n=pages_failed, m=pages_total)
            )
        elif pages_not_full:
            detail = join(
                detail, RPL.V1_DETAIL_PAGES_NOT_FULL(n=pages_not_full, m=pages_total)
            )
        return [_t(data, RPL.V1_COMPLETED_WITH_FAILURES(detail=detail))]
    if status == "failed":
        return [_t(data, RPL.V1_FAILED())]
    if status == "stopped":
        return [_t(data, RPL.V1_STOPPED())]
    if status == "interrupted":
        return [_t(data, RPL.V1_INTERRUPTED())]
    if status == "paused":
        return [_t(data, RPL.V1_PAUSED())]
    if status == "running":
        return [_t(data, RPL.V1_RUNNING())]
    if status == "completed_with_limits":
        return [
            _t(
                data,
                RPL.V1_COMPLETED_WITH_LIMITS(n=pages_not_full, m=pages_total),
            )
        ]
    if status == "unknown":
        return [_t(data, RPL.V1_UNKNOWN())]
    return []


def _provider_limitation_lines(data: dict) -> list[str]:
    """Honest, localised provider-usage statement: configured, attempted, used or unknown."""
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
                _t(data, RPL.PROVIDER_EXTERNAL_REQUESTS(n=live))
            ]
        else:
            lines = [
                _t(
                    data,
                    RPL.PROVIDER_EXTERNAL_RESPONSES(
                        n=int(responses),
                        provider=names or RPL.EXTERNAL_SERVICE(),
                    ),
                )
            ]
        if model:
            lines.append(_t(data, RPL.PROVIDER_MODEL_EXTERNAL(model=model)))
        return lines
    if state == "attempted_refused_locally":
        refusals = int(ai.get("local_refused_provider_responses") or 0)
        lines = [
            _t(data, RPL.PROVIDER_ATTEMPTED_REFUSED(n=refusals))
        ]
        if model:
            lines.append(_t(data, RPL.PROVIDER_MODEL_CONFIGURED(model=model)))
        return lines
    if state == "scripted_local":
        return [_t(data, RPL.PROVIDER_SCRIPTED())]
    if state == "offline_local":
        lines = [_t(data, RPL.PROVIDER_OFFLINE())]
        if model:
            lines.append(_t(data, RPL.PROVIDER_MODEL_INSTALLED_NOT_USED(model=model)))
        return lines
    if state == "configured_not_invoked":
        lines = [_t(data, RPL.PROVIDER_CONFIGURED_NOT_INVOKED())]
        if model:
            lines.append(_t(data, RPL.PROVIDER_MODEL_CONFIGURED(model=model)))
        return lines
    if state == "no_visual_pass":
        return [_t(data, RPL.PROVIDER_NO_VISUAL_PASS())]
    return [_t(data, RPL.PROVIDER_UNKNOWN())]


def _limitations(data: dict) -> list[str]:
    ai = data.get("ai") or {}
    provider_origin = bool(ai.get("provider_used")) or int(
        ai.get("visual_findings") or 0
    ) > 0
    if provider_origin:
        # A provider-origin finding is a recorded model proposal, not a local
        # dimension calculation. Say both, and point to the origin section; do
        # not flatten every finding into one origin.
        origin_line = _t(data, RPL.BASE_ORIGIN_PROVIDER())
    else:
        origin_line = _t(data, RPL.BASE_ORIGIN_LOCAL())
    out: list[str] = [
        _t(data, RPL.BASE_RECORD_ONLY()),
        origin_line,
        _t(data, RPL.BASE_COVERAGE_NOT_EXHAUSTIVE()),
        _t(data, RPL.BASE_EVIDENCE_LOCATIONS()),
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
            reason_suffix = f" ({cross_view_reason})" if cross_view_reason else ""
            if cross_view_status == "failed":
                out.append(
                    _t(data, RPL.CROSS_VIEW_FAILED(reason=reason_suffix))
                )
            else:
                status_label = {
                    "stopped": RPL.CROSS_VIEW_LABEL_STOPPED(),
                    "interrupted": RPL.CROSS_VIEW_LABEL_INTERRUPTED(),
                }.get(
                    cross_view_status,
                    RPL.CROSS_VIEW_LABEL_OTHER(status=cross_view_status),
                )
                out.append(
                    _t(
                        data,
                        RPL.CROSS_VIEW_NOT_COMPLETED(
                            label=status_label, reason=reason_suffix
                        ),
                    )
                )
        if native_cmp.get("status") == "completed":
            out.append(_t(data, RPL.NATIVE_MECHANICAL()))
            refused = sum(
                int(v)
                for v in (native_cmp.get("refusal_counts") or {}).values()
            )
            if refused:
                out.append(_t(data, RPL.NATIVE_REFUSED(n=refused)))
            quarantined = int(
                native_cmp.get("cross_view_quarantined_candidates") or 0
            )
            if quarantined:
                out.append(
                    _t(data, RPL.NATIVE_CROSS_VIEW_QUARANTINED(n=quarantined))
                )
            if int(native_cmp.get("cross_view_refusal_events") or 0):
                refusal_events = int(
                    native_cmp.get("cross_view_refusal_events") or 0
                )
                other_refusals = max(0, refusal_events - quarantined)
                if other_refusals:
                    out.append(
                        _t(data, RPL.NATIVE_CROSS_VIEW_REFUSALS(n=other_refusals))
                    )
            suppressed = int(
                native_cmp.get("pairs_suppressed_by_subject_anchor") or 0
            )
            if suppressed:
                out.append(
                    _t(data, RPL.NATIVE_SUBJECT_ANCHOR_SUPPRESSED(n=suppressed))
                )
            cross_revision_gap = cross_revision_engineering_gap(native_cmp)
            if cross_revision_gap:
                out.append(
                    _t(data, RPL.NATIVE_CROSS_REVISION_GAP(gap=cross_revision_gap))
                )
            cross_revision_admitted = int(
                native_cmp.get("cross_revision_pairs_admitted") or 0
            )
            cross_revision_different = int(
                native_cmp.get("cross_revision_different_comparisons") or 0
            )
            if cross_revision_admitted:
                out.append(
                    _t(
                        data,
                        RPL.NATIVE_CROSS_REVISION_ADMITTED(
                            n=cross_revision_admitted,
                            tail=(
                                RPL.NATIVE_CROSS_REVISION_CHANGES(
                                    n=cross_revision_different
                                )
                                if cross_revision_different
                                else RPL.NATIVE_CROSS_REVISION_NO_CHANGE()
                            ),
                        ),
                    )
                )
            cross_revision_refused = int(
                native_cmp.get("cross_revision_pairs_refused") or 0
            )
            if cross_revision_refused:
                out.append(
                    _t(data, RPL.NATIVE_CROSS_REVISION_REFUSED(n=cross_revision_refused))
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
                        _t(
                            data,
                            RPL.NATIVE_SUBJECT_LOCAL_UNPROVEN(
                                n=subject_local_unproven
                            ),
                        )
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
                        _t(data, RPL.NATIVE_OCR_OR_UNPROVEN(n=ocr_or_unproven))
                    )
            cross_revision_quarantined = int(
                native_cmp.get("cross_revision_quarantined_candidates") or 0
            )
            if cross_revision_quarantined:
                out.append(
                    _t(
                        data,
                        RPL.NATIVE_CROSS_REVISION_QUARANTINED(
                            n=cross_revision_quarantined
                        ),
                    )
                )
        else:
            status = native_cmp.get("status") or GL.UNKNOWN()
            reason = native_cmp.get("reason")
            out.append(
                _t(
                    data,
                    RPL.NATIVE_NOT_COMPLETED(
                        status=status,
                        reason=(
                            RPL.NATIVE_NOT_COMPLETED_REASON(reason=reason)
                            if reason
                            else ""
                        ),
                    ),
                )
            )
    out.extend(_v1_visual_limitation_lines(data))
    analysis_cov = data.get("analysis_coverage") or {}
    if analysis_cov.get("overall_status") in ("partially_analyzed", "not_analyzed"):
        out.append(_t(data, RPL.OVERALL_PARTIAL()))
    if not data["review_history"].get("audit_events_available"):
        out.append(_t(data, RPL.LEGACY_HISTORY()))
    freshness = data.get("source_freshness") or {}
    if freshness and freshness.get("stale"):
        changed = len(freshness.get("changed_files") or [])
        missing = len(freshness.get("missing_files") or [])
        unreadable = len(freshness.get("unreadable_files") or [])
        out.append(
            _t(
                data,
                RPL.FRESHNESS_STALE(
                    changed=changed, missing=missing, unreadable=unreadable
                ),
            )
        )
        for item in freshness.get("limitations") or []:
            out.append(str(item))
    elif freshness and freshness.get("verification_limited"):
        out.append(_t(data, RPL.FRESHNESS_VERIFICATION_LIMITED()))
        for item in freshness.get("limitations") or []:
            out.append(str(item))
    v2 = (data.get("analysis_mode") or {}).get("v2")
    if v2 and not v2.get("engineering_complete"):
        unresolved = int(v2.get("unresolved_mandatory") or 0)
        out.append(_t(data, RPL.V2_INCOMPLETE(n=unresolved)))
    comparison_data = data.get("comparisons") or {}
    comparison_states = _comparison_state_counts(comparison_data)
    comparable_count = int(comparison_states.get("comparable_equal", 0)) + int(
        comparison_states.get("comparable_different", 0)
    )
    if v2 and not comparable_count:
        out.append(_t(data, RPL.V2_NO_COMPARISON()))
    review = data.get("drawing_set_review") or {}
    inventory = data.get("inventory") or {}
    total_pages = int(inventory.get("total_pages") or 0)
    processed_pages = int(inventory.get("processed_pages") or 0)
    incomplete_pages = int(inventory.get("incomplete_pages") or 0)
    failed_pages = int(inventory.get("failed_pages") or 0)
    alternative_pages = int(inventory.get("alternative_required_pages") or 0)
    if total_pages and (incomplete_pages or failed_pages):
        out.append(
            _t(
                data,
                RPL.INVENTORY_EXTRACTION_PARTIAL(
                    processed=processed_pages,
                    total=total_pages,
                    incomplete=incomplete_pages,
                    failed=failed_pages,
                ),
            )
        )
    if alternative_pages:
        out.append(
            _t(data, RPL.INVENTORY_ALTERNATIVE_PAGES(n=alternative_pages))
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
            _t(
                data,
                RPL.INVENTORY_UNACCOUNTED(
                    n=len(unaccounted), m=len(inventory_files)
                ),
            )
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
            out.append(_t(data, RPL.INVENTORY_UNSUPPORTED(n=unsupported)))
        if corrupt:
            out.append(_t(data, RPL.INVENTORY_CORRUPT(n=corrupt)))
        if duplicates:
            out.append(_t(data, RPL.INVENTORY_DUPLICATES(n=duplicates)))
    if review.get("available"):
        out.append(_t(data, RPL.REVIEW_AVAILABLE()))
        if int(review.get("counts", {}).get("review_groups") or 0):
            out.append(_t(data, RPL.REVIEW_MISSING_TARGET()))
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


def _coverage_page_text(analysis_cov: dict, locale: str = "is") -> str:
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
        return _t(locale, RBD.COV_PAGE_NOT_EVALUATED(total=total))
    return _t(locale, RBD.COV_PAGE_NORMAL(evaluated=evaluated, total=total))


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


def _cmp_reading(anchor: dict, stored_raw, stored_normalized, locale: str = "is") -> str:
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
        return _t(locale, RCM.READING_UNIT(raw=raw_text, norm=norm_text, unit=unit))
    return _t(locale, RCM.READING_NO_UNIT(raw=raw_text, norm=norm_text))


def _cmp_side_label(item: dict, side: str, locale: str = "is") -> str:
    duplicate = item.get("duplicate_submission") or {}
    if duplicate:
        submission = duplicate.get(side) or {}
        rel_path = submission.get("rel_path")
        file_name = (
            _basename(rel_path)
            if rel_path
            else GL.UNKNOWN_FILE().render(normalize_locale(locale))
        )
        date = str(submission.get("submission_date") or "").strip()
        page_index = submission.get("page_index")
        page = _cmp_page(locale, page_index if isinstance(page_index, int) else None)
        date_text = _t(locale, RCM.SIDE_SUBMITTED(date=date)) if date else ""
        return _cmp_text(f"{file_name} · {page}{date_text}")
    ident = item.get(f"{side}_identifier")
    if not ident:
        ident = item.get(f"{side}_page_uid") or RCM.SIDE_UNKNOWN_DRAWING().render(
            normalize_locale(locale)
        )
    return _cmp_text(ident)


def _cmp_duplicate_submission(item: dict, locale: str = "is") -> str | None:
    duplicate = item.get("duplicate_submission") or {}
    if not duplicate:
        return None
    identity = duplicate.get("identity") or {}
    source = duplicate.get("source") or {}
    target = duplicate.get("target") or {}
    jaccard = identity.get("page_structure_jaccard")
    floor = identity.get("structural_floor")
    jaccard_text = (
        _t(
            locale,
            RCM.DUP_JACCARD(jaccard=float(jaccard), floor=float(floor)),
        )
        if isinstance(jaccard, (int, float)) and isinstance(floor, (int, float))
        else _t(locale, RCM.DUP_JACCARD_MISSING())
    )
    unknown = GL.UNKNOWN().render(normalize_locale(locale))
    source_date = str(source.get("submission_date") or "").strip() or unknown
    target_date = str(target.get("submission_date") or "").strip() or unknown
    scale = identity.get("scale") or RCM.DUP_SCALE_UNKNOWN().render(
        normalize_locale(locale)
    )
    printed = str(duplicate.get("printed_sheet_identifier") or "").strip()
    identity_text = (
        _t(locale, RCM.DUP_IDENTITY_AUTHORITATIVE(printed=printed))
        if duplicate.get("authoritative_drawing_number") and printed
        else _t(locale, RCM.DUP_IDENTITY_UNCONFIRMED())
    )
    return _t(
        locale,
        RCM.DUP_TEXT(
            scale=scale,
            source_date=source_date,
            target_date=target_date,
            jaccard=jaccard_text,
            identity=identity_text,
        ),
    )


def _cmp_grid_correspondence(item: dict, locale: str = "is") -> str | None:
    grid = item.get("grid_correspondence") or {}
    if not grid:
        return None
    axis = grid.get("axis_pair") or []
    axis_text = (
        "-".join(str(value) for value in axis)
        if axis
        else _t(locale, RCM.GRID_AXIS_MISSING())
    )
    orientation = str(grid.get("orientation") or "").strip().upper()
    orientation_text = (
        _t(locale, RCM.GRID_ORIENTATION_H())
        if orientation == "H"
        else _t(locale, RCM.GRID_ORIENTATION_V())
        if orientation == "V"
        else _t(locale, RCM.GRID_ORIENTATION_UNKNOWN())
    )
    source = grid.get("source") or {}
    target = grid.get("target") or {}

    def _value(side: dict, key: str) -> str:
        value = side.get(key)
        if isinstance(value, (int, float)):
            return f"{float(value):.1f}"
        return _t(locale, RCM.GRID_VALUE_MISSING())

    return _t(
        locale,
        RCM.GRID_TEXT(
            axis=axis_text,
            orientation=orientation_text,
            source_value=_value(source, "printed_value_mm"),
            target_value=_value(target, "printed_value_mm"),
            source_span=_value(source, "grid_line_span_mm"),
            target_span=_value(target, "grid_line_span_mm"),
        ),
    )


def _cmp_location(item: dict, side: str, locale: str = "is") -> str:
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
    drawing = _cmp_side_label(item, side, locale)
    page = _cmp_page(locale, page_index)
    if point is None:
        coords = _t(locale, RCM.LOC_NO_COORDS())
    else:
        try:
            coords = f"({float(point['x']):.1f}, {float(point['y']):.1f}) pt"
        except (KeyError, TypeError, ValueError):
            coords = _t(locale, RCM.LOC_INVALID_COORDS())
    status = _cmp_text(location.get("status"))
    factory = {
        "exact": RCM.LOC_STATUS_EXACT,
        "approximate": RCM.LOC_STATUS_APPROXIMATE,
        "sheet_only": RCM.LOC_STATUS_SHEET_ONLY,
    }.get(status)
    if factory is not None:
        status_label = factory().render(normalize_locale(locale))
    else:
        status_label = status or GL.UNKNOWN().render(normalize_locale(locale))
    pdf = (
        _basename(rel_path)
        if rel_path
        else RCM.LOC_PDF_UNKNOWN().render(normalize_locale(locale))
    )
    return _t(
        locale,
        RCM.LOC_TEXT(
            drawing=drawing,
            pdf=pdf,
            page=page,
            coords=coords,
            status=status_label,
        ),
    )


def _cmp_basis(item: dict, locale: str = "is") -> str:
    parts = []
    for side in ("source", "target"):
        anchor = item.get(f"{side}_evidence") or {}
        basis = (item.get("basis") or {}).get(side) or anchor.get("basis")
        unit_basis = (item.get("unit_basis") or {}).get(side) or anchor.get("unit_basis")
        datum = (item.get("datum") or {}).get(side) or anchor.get("datum")
        parts.append(
            _t(
                locale,
                RCM.BASIS_TEXT(
                    label=(
                        RCM.BASIS_SIDE_SOURCE()
                        if side == "source"
                        else RCM.BASIS_SIDE_TARGET()
                    ),
                    basis=(
                        _pres(locale, "value", basis)
                        if basis
                        else _t(locale, RCM.BASIS_UNRECORDED())
                    ),
                    unit=(
                        _pres(locale, "value", unit_basis)
                        if unit_basis
                        else _t(locale, RCM.BASIS_UNRECORDED())
                    ),
                    datum=(
                        _pres(locale, "value", datum)
                        if datum
                        else _t(locale, RCM.BASIS_DATUM_MISSING())
                    ),
                ),
            )
        )
    return " · ".join(parts)


def _cmp_detail_pairs(item: dict, locale: str = "is") -> list[tuple[str, str]]:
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
    property_label = _pres(locale, "property", property_name)
    # Keep the canonical stored identifiers in the technical appendix; the
    # localized label is shown alongside them, never instead of them.
    element = (
        _cmp_text(element_id)
        or _cmp_text(property_name)
        or _pres(locale, "ctype", _cmp_text(item.get("comparison_type")))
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
        element = f"{element} ({_pres(locale, 'direction', direction)})"
    group = _comparison_group_key(state)
    comparison_type = _cmp_text(item.get("comparison_type"))
    measurement = presentation_is.is_measurement_comparison(comparison_type, _cmp_text(property_name))
    approximate = [
        side for side in ("source", "target")
        if (item.get("approximate") or {}).get(side)
        or ((item.get(f"{side}_evidence") or {}).get("approximate"))
    ]
    caveat = _pres(locale, "note", state, measurement=measurement)
    mechanical_factory = {
        "conflicting_source_observations": RCM.MECH_CONFLICTING_SOURCE,
        "model_verdict_conflicts_with_evidence": RCM.MECH_MODEL_CONFLICT,
        "incomplete_or_failed": RCM.MECH_INCOMPLETE,
        "insufficient_evidence": RCM.MECH_INSUFFICIENT,
        "model_claim_unsupported": RCM.MECH_MODEL_CLAIM,
    }.get(state)
    mechanical = (
        _t(locale, mechanical_factory())
        if mechanical_factory is not None
        else _t(locale, RCM.MECH_EQUAL_DIRECTION())
        if group == "comparable_equal" and measurement and has_direction
        else _t(locale, RCM.MECH_EQUAL_MEASUREMENT())
        if group == "comparable_equal" and measurement
        else _t(locale, RCM.MECH_EQUAL_IDENTIFIER())
        if group == "comparable_equal"
        else _t(locale, RCM.MECH_DIFFERENT_MEASUREMENT())
        if group == "comparable_different" and measurement
        else _t(locale, RCM.MECH_DIFFERENT_IDENTIFIER())
        if group == "comparable_different"
        else _t(locale, RCM.MECH_CANNOT_COMPARE())
    )
    duplicate_text = _cmp_duplicate_submission(item, locale)
    grid_text = _cmp_grid_correspondence(item, locale)
    state_label = _pres(locale, "state", state)
    outcome_label = _pres(locale, "outcome", outcome)
    authority_label = _pres(locale, "authority", authority)
    reason = _cmp_text(item.get("reason"))
    rows = [
        (
            _t(locale, RCM.ROW_COMPARISON()),
            f"{_cmp_side_label(item, 'source', locale)} → {_cmp_side_label(item, 'target', locale)}",
        ),
        (_t(locale, RCM.ROW_ELEMENT()), _cmp_text(element)),
        (
            _t(locale, RCM.ROW_VALUES()),
            f"{_cmp_reading(item.get('source_evidence') or {}, item.get('source_value_raw'), item.get('source_value_normalized'), locale)}"
            "  →  "
            f"{_cmp_reading(item.get('target_evidence') or {}, item.get('target_value_raw'), item.get('target_value_normalized'), locale)}",
        ),
        (_t(locale, RCM.ROW_BASIS()), _cmp_basis(item, locale)),
        *(
            [(_t(locale, RCM.ROW_DUPLICATE()), duplicate_text)]
            if duplicate_text
            else []
        ),
        *(
            [(_t(locale, RCM.ROW_GRID()), grid_text)]
            if grid_text
            else []
        ),
        (_t(locale, RCM.ROW_LOCATION_SOURCE()), _cmp_location(item, "source", locale)),
        (_t(locale, RCM.ROW_LOCATION_TARGET()), _cmp_location(item, "target", locale)),
        (
            _t(locale, RCM.ROW_RESULT()),
            _t(
                locale,
                RCM.RESULT_TEXT(
                    state=state_label,
                    outcome=outcome_label,
                    authority=authority_label,
                ),
            ),
        ),
        (_t(locale, RCM.ROW_MECHANICAL()), mechanical),
        (
            _t(locale, RCM.ROW_REASON()),
            _cmp_reason(locale, item.get("reason")),
        ),
        (
            _t(locale, RCM.HUMAN_REVIEW_HEADING()),
            caveat
            + (
                _t(
                    locale,
                    RCM.CAVEAT_APPROXIMATE(sides=", ".join(approximate)),
                )
                if approximate else ""
            ),
        ),
        (
            _t(locale, RCM.TECHNICAL()),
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
                        reason
                        if _cmp_reason_or_none(locale, reason)
                        is None
                        else None,
                    ),
                )
                if value
            ),
        ),
    ]
    if property_label and property_label != _cmp_text(property_name):
        rows.insert(2, (_t(locale, RCM.ROW_PROPERTY_LABEL()), property_label))
    if item.get("machine_stale"):
        stale_reason = _cmp_text(item.get("machine_stale_reason")) or _cmp_text(
            item.get("reason")
        )
        result_index = next(
            (
                index
                for index, (label, _value) in enumerate(rows)
                if label == _t(locale, RCM.ROW_RESULT())
            ),
            len(rows) - 1,
        )
        stale_status = _t(locale, RCM.STATUS_STALE())
        rows.insert(
            result_index + 1,
            (
                _t(locale, RCM.ROW_DATA_STATUS()),
                _t(locale, RCM.STATUS_STALE_WITH_REASON(status=stale_status, reason=stale_reason))
                if stale_reason
                else stale_status,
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
        execution_label = _t(data, RPS.EXEC_V2_FAILED())
    elif v2_interrupted:
        execution_status = "interrupted"
        execution_label = _t(data, RPS.EXEC_INTERRUPTED())
    elif v2_stopped:
        execution_status = "stopped"
        execution_label = _t(data, RPS.EXEC_STOPPED())
    elif v2_paused:
        execution_status = "paused"
        execution_label = _t(data, RPS.EXEC_PAUSED())
    elif v2_running:
        execution_status = "running"
        execution_label = _t(data, RPS.EXEC_RUNNING())
    elif raw_run_status in {"failed", "error"}:
        execution_status = "failed"
        execution_label = _t(data, RPS.EXEC_FAILED())
    elif raw_run_status == "interrupted":
        execution_status = "interrupted"
        execution_label = _t(data, RPS.EXEC_INTERRUPTED())
    elif raw_run_status in {"stopped", "cancelled"}:
        execution_status = "stopped"
        execution_label = _t(data, RPS.EXEC_STOPPED())
    elif raw_run_status in {"paused", "pausing"}:
        execution_status = "paused"
        execution_label = _t(data, RPS.EXEC_PAUSED())
    elif raw_run_status in {"running", "queued"}:
        execution_status = "running"
        execution_label = _t(data, RPS.EXEC_RUNNING())
    elif v1_failed:
        execution_status = "failed"
        execution_label = _t(data, RPS.EXEC_V1_FAILED())
    elif v1_interrupted:
        execution_status = "interrupted"
        execution_label = _t(data, RPS.EXEC_INTERRUPTED())
    elif v1_stopped:
        execution_status = "stopped"
        execution_label = _t(data, RPS.EXEC_STOPPED())
    elif v1_paused:
        execution_status = "paused"
        execution_label = _t(data, RPS.EXEC_PAUSED())
    elif v1_running:
        execution_status = "running"
        execution_label = _t(data, RPS.EXEC_RUNNING())
    elif v1_completed_with_failures:
        execution_status = "completed_with_failures"
        detail = RPS.EXEC_DETAIL_TASKS(n=v1_tasks_failed, m=v1_tasks_total)
        if v1_pages_failed:
            detail = join(detail, RPS.EXEC_DETAIL_PAGES_FAILED(n=v1_pages_failed))
        elif v1_pages_not_full:
            detail = join(
                detail, RPS.EXEC_DETAIL_PAGES_NOT_FULL(n=v1_pages_not_full)
            )
        execution_label = _t(data, RPS.EXEC_COMPLETED_WITH_FAILURES(detail=detail))
    elif v1_unknown:
        execution_status = "unknown"
        execution_label = _t(data, RPS.EXEC_V1_UNKNOWN())
    elif raw_run_status not in {"completed", "complete"}:
        execution_status = "incomplete"
        execution_label = _t(data, RPS.EXEC_INCOMPLETE())
    elif v1_completed_with_limits:
        execution_status = "completed_with_limits"
        execution_label = _t(data, RPS.EXEC_COMPLETED_WITH_LIMITS())
    elif engineering_complete or not v2:
        execution_status = "completed"
        execution_label = _t(data, RPS.EXEC_COMPLETED())
    else:
        execution_status = "completed_with_limits"
        execution_label = _t(data, RPS.EXEC_COMPLETED_WITH_LIMITS())
    analysis_cov = data.get("analysis_coverage") or {}
    coverage_status = str(analysis_cov.get("overall_status") or "")
    # These describe the *applicable engineering rule set*, not a claim that
    # every possible construction check was performed. A package can have
    # complete reading coverage and still have very limited engineering
    # coverage (for example no comparable subject), so the label must not say
    # "full engineering coverage" for an ordinary V1 completion.
    coverage_labels = {
        "fully_analyzed": RPS.COVERAGE_FULLY_ANALYZED(),
        "analyzed_with_findings": RPS.COVERAGE_WITH_FINDINGS(),
        "analyzed_with_no_reportable_findings": RPS.COVERAGE_NO_FINDINGS(),
        "partially_analyzed": RPS.COVERAGE_PARTIAL(),
        "not_analyzed": RPS.COVERAGE_NOT_ANALYZED(),
        "not_evaluated": RPS.COVERAGE_NOT_EVALUATED(),
    }
    # ``coverage_partial`` mirrors the former ``coverage.startswith("Hlutaþekja")``
    # test structurally, so the gap composition never branches on rendered text.
    coverage_partial = True
    if v2.get("engineering_complete"):
        coverage = _t(data, RPS.COVERAGE_FULL())
        coverage_partial = False
    elif v2_failed:
        coverage = _t(data, RPS.COVERAGE_V2_FAILED())
    elif v2_interrupted:
        coverage = _t(data, RPS.COVERAGE_V2_INTERRUPTED())
    elif v2_stopped:
        coverage = _t(data, RPS.COVERAGE_V2_STOPPED())
    elif v2_paused:
        coverage = _t(data, RPS.COVERAGE_V2_PAUSED())
    elif v2:
        coverage = _t(
            data,
            RPS.COVERAGE_V2_UNRESOLVED(
                n=int(v2.get("unresolved_mandatory") or 0)
            ),
        )
    elif v1_failed:
        coverage = _t(data, RPS.COVERAGE_V1_FAILED())
    elif v1_interrupted:
        coverage = _t(data, RPS.COVERAGE_V1_INTERRUPTED())
    elif v1_stopped:
        coverage = _t(data, RPS.COVERAGE_V1_STOPPED())
    elif v1_paused:
        coverage = _t(data, RPS.COVERAGE_V1_PAUSED())
    elif v1_running:
        coverage = _t(data, RPS.COVERAGE_V1_RUNNING())
    elif v1_completed_with_failures:
        coverage = _t(
            data,
            RPS.COVERAGE_V1_FAILURES(
                n=v1_tasks_failed,
                m=v1_tasks_total,
                pages=(
                    RPS.EXEC_DETAIL_PAGES_FAILED(n=v1_pages_failed)
                    if v1_pages_failed
                    else ""
                ),
            ),
        )
    elif v1_completed_with_limits:
        coverage = _t(
            data,
            RPS.COVERAGE_V1_NOT_FULL(n=v1_pages_not_full, m=v1_pages_total),
        )
    elif v1_unknown:
        coverage = _t(data, RPS.COVERAGE_V1_UNKNOWN())
    else:
        coverage_label = coverage_labels.get(coverage_status)
        if coverage_label is None:
            coverage = _t(data, RPS.COVERAGE_DEFAULT())
        else:
            coverage = _t(data, coverage_label)
        coverage_partial = False
    # CORE 3A-F: a completed V2/V1 pass does not repair a failed/stopped same-sheet
    # cross-view pass. The cross-view gap takes precedence over any "complete"
    # claim on every PDF surface; when a V1 visual gap already explains partial
    # coverage, both reasons are named instead of hiding one.
    cross_view_gap = cross_view_engineering_gap(
        data.get("native_dimension_comparison") or {}
    )
    if cross_view_gap:
        gap_label = {
            "failed": RPS.GAP_FAILED(),
            "stopped": RPS.GAP_STOPPED(),
            "interrupted": RPS.GAP_INTERRUPTED(),
        }.get(
            cross_view_gap,
            RPS.GAP_OTHER(status=cross_view_gap),
        )
        if v1_visual_gap and coverage_partial:
            coverage = _t(
                data,
                RPS.COVERAGE_APPEND_GAP(coverage=coverage, label=gap_label),
            )
        else:
            coverage = _t(data, RPS.COVERAGE_PARTIAL_PREFIX(label=gap_label))
    return {
        "execution_status": execution_status,
        "execution_label": execution_label,
        "coverage": coverage,
        "locale": _locale_of(data),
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
    """Explicit, localised V1 visual-execution statement for both report kinds."""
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
    preserve = _t(execution, RPS.CALLOUT_PRESERVE())
    if status == "completed_with_failures":
        detail = RPL.V1_DETAIL_TASKS(n=tasks_failed, m=tasks_total)
        if pages_failed:
            detail = join(
                detail, RPL.V1_DETAIL_PAGES_FAILED(n=pages_failed, m=pages_total)
            )
        elif pages_not_full:
            detail = join(
                detail, RPL.V1_DETAIL_PAGES_NOT_FULL(n=pages_not_full, m=pages_total)
            )
        return _t(
            execution,
            RPS.CALLOUT_COMPLETED_WITH_FAILURES(detail=detail, preserve=preserve),
        )
    if status == "failed":
        return _t(execution, RPS.CALLOUT_FAILED(preserve=preserve))
    if status == "stopped":
        return _t(execution, RPS.CALLOUT_STOPPED())
    if status == "interrupted":
        return _t(execution, RPS.CALLOUT_INTERRUPTED())
    if status == "paused":
        return _t(execution, RPS.CALLOUT_PAUSED())
    if status == "running":
        return _t(execution, RPS.CALLOUT_RUNNING())
    if status == "completed_with_limits":
        return _t(
            execution,
            RPS.CALLOUT_COMPLETED_WITH_LIMITS(n=pages_not_full, m=pages_total),
        )
    if status == "unknown":
        return _t(execution, RPS.CALLOUT_UNKNOWN())
    return None


def _provider_mode_label(ai: dict, source="is") -> str:
    """One localised configured/attempted/used/unknown provider label."""
    state = str(ai.get("provider_state") or "unknown")
    responses = ai.get("external_provider_responses")
    if state == "external_confirmed":
        count = (
            int(responses)
            if responses is not None
            else int(ai.get("live_requests") or 0)
        )
        return _t(source, RPS.PROVIDER_MODE_EXTERNAL(n=count))
    if state == "attempted_refused_locally":
        count = int(ai.get("local_refused_provider_responses") or 0)
        return _t(source, RPS.PROVIDER_MODE_ATTEMPTED_REFUSED(n=count))
    if state == "scripted_local":
        return _t(source, RPS.PROVIDER_MODE_SCRIPTED())
    if state == "offline_local":
        return _t(source, RPS.PROVIDER_MODE_OFFLINE())
    if state == "configured_not_invoked":
        return _t(source, RPS.PROVIDER_MODE_CONFIGURED_NOT_INVOKED())
    if state == "no_visual_pass":
        return _t(source, RPS.PROVIDER_MODE_NO_VISUAL_PASS())
    return _t(source, RPS.PROVIDER_MODE_UNKNOWN())


def _source_verification_callout(freshness: dict, source="is") -> str | None:
    """Truthful, localised warning when current source content cannot be verified.

    Never describes unavailability as proof that the drawing changed. The
    historical result and human review remain visible; only current machine
    confirmation is withheld.
    """
    if not freshness or not freshness.get("verification_limited"):
        return None
    if not freshness.get("source_root_available", True):
        detail = _t(source, RPS.SOURCE_DETAIL_ROOT_UNAVAILABLE())
    else:
        detail = _t(source, RPS.SOURCE_DETAIL_PARTLY_UNVERIFIABLE())
    return _t(source, RPS.SOURCE_CALLOUT(detail=detail))


def render_report(data: dict, options: ReportOptions, fonts: Fonts,
                  renderer: _EvidenceRenderer | None) -> "object":
    w = _Writer(fonts, template=options.template)
    run = data["run"]
    project = data["project"]
    generated_at = _format_date(data["generated_at"])
    revision = options.report_revision or "01"
    total_included = len(data["included"])
    report_kind = normalize_report_kind(options.report_kind)
    locale = _locale_of(data)
    english = locale == "en"
    title = options.report_title or (
        _t(data, _REPORT_TITLES_EN[report_kind]())
        if english
        else REPORT_KIND_TITLES_IS[report_kind]
    )
    subtitle = (
        _t(data, _REPORT_SUBTITLES_EN[report_kind]())
        if english
        else REPORT_KIND_SUBTITLES_IS[report_kind]
    )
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
    w.heading(_t(data, RBD.HEADING_SUMMARY()), space_before=0)
    w.callout(_t(data, RBD.DISCLAIMER()))
    freshness = data.get("source_freshness") or {}
    if freshness and freshness.get("stale"):
        w.callout(_t(data, RBD.WARNING_STALE()))
    unavailable_warning = _source_verification_callout(freshness, options)
    if unavailable_warning:
        w.callout(unavailable_warning)
    v2_detail = execution["v2"]
    if execution["v2_failed"]:
        w.callout(
            _t(
                data,
                RBD.WARNING_V2_FAILED(
                    reason=str(
                        v2_detail.get("failure_reason")
                        or _t(data, RBD.REASON_NOT_RECORDED())
                    ),
                    n=int(v2_detail.get("unresolved_mandatory") or 0),
                ),
            )
        )
    buckets = data["groups"]
    counts = data["counts"] or {}
    summary_rows = [
        [
            _t(data, RBD.SUMMARY_CONFIRMED()),
            str(len(buckets["confirmed"])),
            _t(data, RBD.SUMMARY_CONFIRMED_NOTE()),
        ],
        [
            _t(data, RBD.SUMMARY_INVESTIGATION()),
            str(len(buckets["investigation"])),
            _t(data, RBD.SUMMARY_INVESTIGATION_NOTE()),
        ],
        [
            _t(data, RBD.SUMMARY_UNREVIEWED()),
            str(len(buckets["unreviewed"])),
            _t(data, RBD.SUMMARY_UNREVIEWED_NOTE()),
        ],
        [
            _t(data, RBD.SUMMARY_REJECTED()),
            str(len(buckets["rejected"])),
            _t(data, RBD.SUMMARY_REJECTED_NOTE()),
        ],
        [
            _t(data, RBD.SUMMARY_STALE()),
            str(len(buckets["stale"])),
            _t(data, RBD.SUMMARY_STALE_NOTE()),
        ],
        [
            _t(data, RBD.SUMMARY_TOTAL()),
            str(total_included),
            _t(data, RBD.SUMMARY_TOTAL_NOTE()),
        ],
        [
            _t(data, RBD.SUMMARY_ALL()),
            str(counts.get("total", total_included)),
            _t(data, RBD.SUMMARY_ALL_NOTE()),
        ],
    ]
    w.table(
        [
            _t(data, RBD.TABLE_CATEGORY()),
            _t(data, RBD.TABLE_COUNT()),
            _t(data, RBD.TABLE_NOTE()),
        ],
        summary_rows,
        [0.42, 0.12, 0.46],
    )
    w.text(
        _t(data, RBD.SUMMARY_INTRO()),
        size=8.6, color=MUTED, gap=6,
    )
    _input_accountability_section(w, data)
    analysis_cov = data.get("analysis_coverage") or {}
    engineering_cov = analysis_cov.get("engineering_evidence") or {}
    identity_cov = analysis_cov.get("identity_coverage") or {}
    extraction_cov = analysis_cov.get("extraction") or {}
    if analysis_cov:
        w.heading(_t(data, RBD.HEADING_COVERAGE()), size=11)
        w.text(
            _t(
                data,
                RBD.COV_PAGES(
                    text=_coverage_page_text(analysis_cov, locale),
                    native=max(
                        0,
                        int(extraction_cov.get("extracted") or 0)
                        - int(extraction_cov.get("alternative_required") or 0),
                    ),
                    alt=int(extraction_cov.get("alternative_required") or 0),
                    resolved=int(identity_cov.get("resolved_pages") or 0),
                    ambiguous=int(identity_cov.get("ambiguous_pages") or 0),
                    unresolved=int(identity_cov.get("unresolved_pages") or 0),
                    total=int(engineering_cov.get("annotations_total") or 0),
                    supported=int(engineering_cov.get("annotations_supported") or 0),
                    ambiguous_ann=int(engineering_cov.get("annotations_ambiguous") or 0),
                    observed=int(engineering_cov.get("annotations_observed") or 0),
                    refused=int(engineering_cov.get("annotations_refused") or 0),
                    partial=int(engineering_cov.get("annotations_partial") or 0),
                    geometry=int(engineering_cov.get("qualified_geometric_spans") or 0),
                    geometry_pages=int(
                        engineering_cov.get("pages_with_qualified_geometric_span") or 0
                    ),
                    semantic=int(engineering_cov.get("qualified_semantic_subjects") or 0),
                    grid=int(
                        (
                            (analysis_cov.get("measurement_subject_coverage") or {}).get(
                                "subject_class_counts"
                            )
                            or {}
                        ).get("grid_axis_span")
                        or 0
                    ),
                    subject_note=_measurement_subject_note(analysis_cov, locale),
                ),
            ),
            size=8.6, color=MUTED, gap=6,
        )
        doc_cov = analysis_cov.get("ocr_documentary_coverage") or {}
        if int(doc_cov.get("candidates_total") or 0):
            w.text(
                _t(
                    data,
                    RBD.COV_OCR_REFS(
                        total=int(doc_cov.get("candidates_total") or 0),
                        pages=int(doc_cov.get("pages_with_candidates") or 0),
                        corroborated=int(doc_cov.get("corroborated_total") or 0),
                        not_present=int(doc_cov.get("not_present_total") or 0),
                    ),
                ),
                size=8.6, color=MUTED, gap=6,
            )
        doc_qual = analysis_cov.get("ocr_documentary_qualification") or {}
        if int(doc_qual.get("qualified_total") or 0):
            w.text(
                _t(
                    data,
                    RBD.COV_OCR_QUALIFIED(
                        qualified=int(doc_qual.get("qualified_total") or 0),
                        observations=int(doc_qual.get("qualified_observations") or 0),
                    ),
                ),
                size=8.6, color=MUTED, gap=6,
            )
        chain_cov = analysis_cov.get("dimension_chain_coverage") or {}
        if int(chain_cov.get("qualified_chains") or 0):
            w.text(
                _t(
                    data,
                    RBD.COV_CHAIN(
                        chains=int(chain_cov.get("qualified_chains") or 0),
                        pages=int(chain_cov.get("pages_applicable") or 0),
                        exact=int(chain_cov.get("consistent_exact") or 0),
                        rounding=int(chain_cov.get("consistent_within_rounding") or 0),
                        disagreements=int(chain_cov.get("arithmetic_disagreements") or 0),
                    ),
                ),
                size=8.6, color=MUTED, gap=6,
            )
            if int(chain_cov.get("raster_qualified_chains") or 0):
                w.text(
                    _t(
                        data,
                        RBD.COV_CHAIN_RASTER(
                            chains=int(chain_cov.get("raster_qualified_chains") or 0)
                        ),
                    ),
                    size=8.6, color=MUTED, gap=6,
                )
        elif str(chain_cov.get("status") or "") == "not_applicable":
            w.text(
                _t(data, RBD.COV_CHAIN_NONE()),
                size=8.6, color=MUTED, gap=6,
            )
        foundation_cov = analysis_cov.get("foundation_pad_coverage") or {}
        if int(foundation_cov.get("completed_checks") or 0):
            w.text(
                _t(
                    data,
                    RBD.COV_FOUNDATION(
                        types=int(foundation_cov.get("type_definitions") or 0),
                        occurrences=int(foundation_cov.get("occurrences") or 0),
                        checks=int(foundation_cov.get("completed_checks") or 0),
                        consistent=int(foundation_cov.get("consistent") or 0),
                        inconsistent=int(foundation_cov.get("inconsistent") or 0),
                    ),
                ),
                size=8.6, color=MUTED, gap=6,
            )
        elif str(foundation_cov.get("status") or "") == "partial":
            w.text(
                _t(data, RBD.COV_FOUNDATION_PARTIAL()),
                size=8.6, color=MUTED, gap=6,
            )
        opening_cov = analysis_cov.get("opening_schedule_coverage") or {}
        if int(opening_cov.get("completed_checks") or 0):
            w.text(
                _t(
                    data,
                    RBD.COV_OPENING(
                        schedule_pages=int(opening_cov.get("schedule_pages") or 0),
                        types=int(opening_cov.get("types_defined") or 0),
                        checks=int(opening_cov.get("completed_checks") or 0),
                        consistent=int(opening_cov.get("consistent") or 0),
                        inconsistent=int(opening_cov.get("inconsistent") or 0),
                    ),
                ),
                size=8.6, color=MUTED, gap=6,
            )
        elif str(opening_cov.get("status") or "") == "partial":
            w.text(
                _t(data, RBD.COV_OPENING_PARTIAL()),
                size=8.6, color=MUTED, gap=6,
            )
        property_cov = analysis_cov.get("opening_property_coverage") or {}
        if int(property_cov.get("completed_checks") or 0) or int(
            property_cov.get("incompatible_basis_pairs") or 0
        ):
            w.text(
                _t(
                    data,
                    RBD.COV_OPENING_PROPERTY(
                        observations=int(property_cov.get("observations") or 0),
                        schedule_pages=int(property_cov.get("schedule_pages") or 0),
                        hole_pages=int(property_cov.get("hole_pages") or 0),
                        checks=int(property_cov.get("completed_checks") or 0),
                        claims=int(property_cov.get("distinct_claims") or 0),
                        consistent=int(property_cov.get("consistent") or 0),
                        inconsistent=int(property_cov.get("inconsistent") or 0),
                        incompatible=int(
                            property_cov.get("incompatible_basis_pairs") or 0
                        ),
                        incompatible_claims=int(
                            property_cov.get("incompatible_basis_claims") or 0
                        ),
                    ),
                ),
                size=8.6, color=MUTED, gap=6,
            )
        elif str(property_cov.get("status") or "") == "partial":
            w.text(
                _t(data, RBD.COV_OPENING_PROPERTY_PARTIAL()),
                size=8.6, color=MUTED, gap=6,
            )
        level_cov = analysis_cov.get("level_consistency_coverage") or {}
        if int(level_cov.get("completed_checks") or 0):
            w.text(
                _t(
                    data,
                    RBD.COV_LEVEL(
                        pages=int(level_cov.get("pages_with_level_sets") or 0),
                        checks=int(level_cov.get("completed_checks") or 0),
                        consistent=int(level_cov.get("consistent") or 0),
                        inconsistent=int(level_cov.get("inconsistent") or 0),
                    ),
                ),
                size=8.6, color=MUTED, gap=6,
            )
        elif int(level_cov.get("pages_with_level_sets") or 0):
            w.text(
                _t(data, RBD.COV_LEVEL_PARTIAL()),
                size=8.6, color=MUTED, gap=6,
            )
        cov_limitations = analysis_cov.get("limitations") or []
        if cov_limitations:
            shown = "; ".join(
                str(item).strip().rstrip(".") for item in cov_limitations[:5]
            )
            extra = max(0, len(cov_limitations) - 5)
            note = (
                _t(data, RBD.COV_LIMITATIONS_EXTRA(extra=extra)) if extra else ""
            )
            w.text(
                _t(data, RBD.COV_LIMITATIONS(shown=shown, note=note)),
                size=8.6, color=MUTED, gap=6,
            )

    # Skýrslugerð og afmörkun
    w.heading(_t(data, RBD.HEADING_SCOPE()))
    groups = options.resolved_groups()
    scope_rows = [
        [_t(data, RBD.SCOPE_CONFIRMED()), _incl(groups["confirmed"], locale)],
        [_t(data, RBD.SCOPE_INVESTIGATION()), _incl(groups["investigation"], locale)],
        [_t(data, RBD.SCOPE_UNREVIEWED()), _incl(groups["unreviewed"], locale)],
        [_t(data, RBD.SCOPE_REJECTED()), _incl(groups["rejected"], locale)],
        [_t(data, RBD.SCOPE_STALE()), _incl(groups["stale"], locale)],
        [_t(data, RBD.SCOPE_HISTORY()), _incl(options.include_history, locale)],
        [_t(data, RBD.SCOPE_EVIDENCE()), _incl(options.include_evidence, locale)],
    ]
    w.table(
        [_t(data, RBD.TABLE_ITEM()), _t(data, RBD.TABLE_INCLUDED())],
        scope_rows,
        [0.72, 0.28],
    )
    w.text(
        _t(
            data,
            RBD.SCOPE_LINE(
                scope=_scope_label(options),
                disclaimer=_t(data, RBD.DISCLAIMER()),
            ),
        ),
        size=8.6, color=MUTED, gap=6,
    )

    # Verkefna- og greiningarupplýsingar
    w.heading(_t(data, RBD.HEADING_PROJECT()))
    w.key_values([
        (_t(data, RBD.PROJECT_NAME()), project.get("name") or "—"),
        (_t(data, RBD.PROJECT_NUMBER()), project.get("number") or "—"),
        (_t(data, RBD.PROJECT_DISCIPLINE()), project.get("discipline") or "—"),
        (_t(data, RBD.PROJECT_CLIENT()), project.get("client") or "—"),
        (_t(data, RBD.PROJECT_STAGE()), project.get("stage") or "—"),
        (_t(data, RBD.PROJECT_WORK_PACKAGE()), project.get("work_package") or "—"),
        (_t(data, RBD.PROJECT_REVISION()), revision),
        (_t(data, RBD.PROJECT_DATE()), generated_at),
        (_t(data, RBD.PROJECT_AUTHOR()), options.generated_by or "—"),
        (_t(data, RBD.PROJECT_RUN_ID()), run.get("run_id") or "—"),
        (_t(data, RBD.PROJECT_STATUS()), execution["execution_label"]),
        (
            _t(data, RBD.PROJECT_ENGINE()),
            (data.get("run_detail") or {}).get("engine_version") or "—",
        ),
        (
            _t(data, RBD.PROJECT_SOURCE_FOLDER()),
            _source_folder_label(project.get("origin")) or "—",
        ),
    ])
    analysis = data.get("analysis") or {}
    ai = data.get("ai") or {}
    if analysis:
        provider_state = str(ai.get("provider_state") or "")
        if ai.get("provider_used"):
            live_label = _t(data, RBD.LIVE_YES())
        elif provider_state == "unknown":
            live_label = _t(data, RBD.LIVE_UNKNOWN())
        elif provider_state == "attempted_refused_locally":
            live_label = _t(data, RBD.LIVE_REFUSED())
        elif provider_state == "scripted_local":
            live_label = _t(data, RBD.LIVE_SCRIPTED())
        elif provider_state == "configured_not_invoked":
            live_label = _t(data, RBD.LIVE_CONFIGURED())
        else:
            live_label = _t(data, RBD.LIVE_NO())
        w.key_values([
            (_t(data, RBD.PROJECT_ANALYSIS_MODEL()), analysis.get("model") or "—"),
            (_t(data, RBD.PROJECT_LIVE_MODEL()), live_label),
        ])
    ds = data["drawing_set"]
    w.key_values([
        (_t(data, RBD.PROJECT_FILES()), str(ds["file_count"])),
        (_t(data, RBD.PROJECT_PAGES()), str(ds["page_count"])),
    ])
    v2_detail = execution["v2"]
    if v2_detail:
        w.key_values([
            (_t(data, RBD.PROJECT_PROCESSING()), execution["execution_label"]),
            (_t(data, RBD.PROJECT_COVERAGE()), execution["coverage"]),
            (
                _t(data, RBD.PROJECT_OPEN_QUESTIONS()),
                str(len(v2_detail.get("open_questions") or [])),
            ),
        ])
    v1_detail = execution["v1"]
    v1_full = v1_detail.get("full_visual") or {}
    if v1_full.get("available"):
        w.key_values([
            (_t(data, RBD.PROJECT_V1_VISUAL()), execution["execution_label"]),
            (_t(data, RBD.PROJECT_COVERAGE()), execution["coverage"]),
            (
                _t(data, RBD.PROJECT_VISUAL_TASKS()),
                _t(
                    data,
                    RBD.PROJECT_VISUAL_TASKS_VALUE(
                        done=int(v1_full.get("tasks_completed") or 0),
                        failed=int(v1_full.get("tasks_failed") or 0),
                        total=int(v1_full.get("tasks_total") or 0),
                    ),
                ),
            ),
        ])
    visual_callout = _v1_visual_callout(execution)
    if visual_callout:
        w.callout(visual_callout)

    # Teikningasafn
    if ds["files"]:
        w.heading(_t(data, RBD.HEADING_DRAWINGSET()))
        rows = []
        for f in ds["files"]:
            status_key = (
                "alternative_required"
                if f.get("needs_alternative")
                else str(f.get("status") or "")
            )
            if english:
                factory = _FILE_STATUS_EN.get(status_key)
                status_text = (
                    factory().render("en")
                    if factory is not None
                    else (status_key or "—")
                )
            else:
                status_text = _FILE_STATUS_IS.get(status_key, status_key or "—")
            rows.append([
                _basename(f["rel_path"]),
                ", ".join(f["identifiers"]) or "—",
                ", ".join(f["revisions"]) or "—",
                ", ".join(f["scales"]) or "—",
                status_text,
                str(f["page_count"] or "—"),
            ])
        w.table(
            [
                _t(data, RBD.TABLE_FILE()),
                _t(data, RBD.TABLE_DRAWING()),
                _t(data, RBD.TABLE_REVISION()),
                _t(data, RBD.TABLE_SCALE()),
                _t(data, RBD.TABLE_STATUS()),
                _t(data, RBD.TABLE_PAGES()),
            ],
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
        w.heading(_t(data, RBD.HEADING_COMPARISONS()))
        w.text(
            _t(data, RBD.CMP_INTRO()),
            size=8.4, color=MUTED, gap=6,
        )
        if observations.get("count"):
            rows = [
                [
                    _t(data, RBD.CMP_VISUAL_OBSERVATIONS()),
                    str(observations.get("count", 0)),
                    _t(data, RBD.CMP_MODEL_READINGS()),
                ],
                [
                    _t(data, RBD.CMP_REQUIRES_INSPECTION()),
                    str(observations.get("requires_further_inspection", 0)),
                    _t(data, RBD.CMP_UNCONFIRMED()),
                ],
            ]
            w.table(
                [
                    _t(data, RBD.TABLE_ITEM()),
                    _t(data, RBD.TABLE_COUNT()),
                    _t(data, RBD.TABLE_NOTE()),
                ],
                rows, [0.56, 0.14, 0.30])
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
                [
                    _t(data, RBD.CMP_CURRENT()),
                    str(len(current_items)),
                    _t(data, RBD.CMP_CURRENT_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_EQUAL()),
                    str(group_counts["comparable_equal"]),
                    _t(data, RBD.CMP_EQUAL_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_DIFFERENT()),
                    str(group_counts["comparable_different"]),
                    _t(data, RBD.CMP_DIFFERENT_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_NOT_COMPARABLE()),
                    str(group_counts["not_comparable"]),
                    _t(data, RBD.CMP_NOT_COMPARABLE_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_UNRESOLVED()),
                    str(group_counts["unresolved"]),
                    _t(data, RBD.CMP_UNRESOLVED_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_INCOMPLETE()),
                    str(group_counts["incomplete"]),
                    _t(data, RBD.CMP_INCOMPLETE_NOTE()),
                ],
            ])
            if group_counts["other"]:
                rows.append([
                    _t(data, RBD.CMP_OTHER()),
                    str(group_counts["other"]),
                    _t(data, RBD.CMP_OTHER_NOTE()),
                ])
            stale_count = int(comparisons.get("stale_count") or 0)
            if stale_count:
                rows.append([
                    _t(data, RBD.CMP_STALE()),
                    str(stale_count),
                    _t(data, RBD.CMP_STALE_NOTE()),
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
            coverage_note = _t(
                data,
                RBD.CMP_STATUS_NOTE(
                    status=str(
                        native_cmp.get("status")
                        or GL.UNKNOWN().render(locale)
                    )
                ),
            )
            if native_gap:
                coverage_note = _t(data, RBD.CMP_CROSS_VIEW(gap=native_gap))
            cross_revision_gap = cross_revision_engineering_gap(native_cmp)
            if cross_revision_gap and not native_gap:
                coverage_note = _t(
                    data, RBD.CMP_CROSS_REVISION(gap=cross_revision_gap)
                )
            rows.extend([
                [
                    _t(data, RBD.CMP_V1_PAIRS()),
                    str(native_cmp.get("pairs_admitted", 0)),
                    _t(data, RBD.CMP_V1_PAIRS_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_V1_REFUSED()),
                    str(native_cmp.get("pairs_refused", 0)),
                    _t(data, RBD.CMP_REFUSED_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_V1_SUBJECTS()),
                    str(native_cmp.get("subject_pages_covered", 0)),
                    _t(data, RBD.CMP_V1_SUBJECTS_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_V1_COVERAGE()),
                    _t(data, RBD.CMP_FULL() if native_complete else RBD.CMP_PARTIAL()),
                    coverage_note,
                ],
            ])
            if int(native_cmp.get("cross_revision_pairs_considered") or 0):
                rows.extend([
                    [
                        _t(data, RBD.CMP_REV_PAIRS()),
                        str(native_cmp.get("cross_revision_pairs_admitted", 0)),
                        _t(data, RBD.CMP_REV_PAIRS_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_REV_REFUSED()),
                        str(native_cmp.get("cross_revision_pairs_refused", 0)),
                        _t(data, RBD.CMP_REV_REFUSED_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_REV_CHANGES()),
                        str(native_cmp.get("cross_revision_different_comparisons", 0)),
                        _t(data, RBD.CMP_REV_CHANGES_NOTE()),
                    ],
                ])
            if (
                int(native_cmp.get("grid_correspondence_systems_confirmed") or 0)
                or int(native_cmp.get("grid_correspondence_pairs_admitted") or 0)
                or int(native_cmp.get("grid_correspondence_pairs_refused") or 0)
            ):
                rows.extend([
                    [
                        _t(data, RBD.CMP_GRID_SYSTEMS()),
                        str(native_cmp.get("grid_correspondence_systems_confirmed", 0)),
                        _t(data, RBD.CMP_GRID_SYSTEMS_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_GRID_VALUE_FREE_SYSTEMS()),
                        str(
                            native_cmp.get(
                                "grid_correspondence_value_independent_systems_confirmed",
                                0,
                            )
                        ),
                        _t(data, RBD.CMP_GRID_VALUE_FREE_SYSTEMS_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_GRID_PAIRS()),
                        str(native_cmp.get("grid_correspondence_pairs_admitted", 0)),
                        _t(data, RBD.CMP_GRID_PAIRS_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_GRID_VALUE_FREE_PAIRS()),
                        str(
                            native_cmp.get(
                                "grid_correspondence_value_independent_pairs_admitted",
                                0,
                            )
                        ),
                        _t(data, RBD.CMP_GRID_VALUE_FREE_PAIRS_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_GRID_DIFFERENT()),
                        str(
                            native_cmp.get("grid_correspondence_different_comparisons", 0)
                        ),
                        _t(data, RBD.CMP_GRID_DIFFERENT_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_GRID_REFUSED()),
                        str(native_cmp.get("grid_correspondence_pairs_refused", 0)),
                        _t(data, RBD.CMP_GRID_REFUSED_NOTE()),
                    ],
                ])
            if (
                int(native_cmp.get("project_property_pairs_admitted") or 0)
                or int(native_cmp.get("project_property_identity_conflicts") or 0)
                or int(native_cmp.get("project_property_readings") or 0)
            ):
                rows.extend([
                    [
                        _t(data, RBD.CMP_PP_SCOPES()),
                        str(native_cmp.get("project_property_scopes", 0)),
                        _t(data, RBD.CMP_PP_SCOPES_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_PP_READINGS()),
                        str(native_cmp.get("project_property_readings", 0)),
                        _t(data, RBD.CMP_PP_READINGS_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_PP_PAIRS()),
                        str(native_cmp.get("project_property_pairs_admitted", 0)),
                        _t(data, RBD.CMP_PP_PAIRS_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_PP_DIFFERENT()),
                        str(
                            native_cmp.get("project_property_different_comparisons", 0)
                        ),
                        _t(data, RBD.CMP_GRID_DIFFERENT_NOTE()),
                    ],
                    [
                        _t(data, RBD.CMP_PP_IDENTITY()),
                        str(native_cmp.get("project_property_identity_conflicts", 0)),
                        _t(data, RBD.CMP_PP_IDENTITY_NOTE()),
                    ],
                ])
        if pc:
            rows.extend([
                [
                    _t(data, RBD.CMP_PAIR_CANDIDATES()),
                    str(pc.get("candidate_pairs_total", 0)),
                    _t(data, RBD.CMP_PAIR_CANDIDATES_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_PAIR_PLANNED()),
                    str(pc.get("planned_pairs", 0)),
                    _t(data, RBD.CMP_PAIR_PLANNED_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_PAIR_COMPARED()),
                    str(pc.get("pairs_compared", 0)),
                    _t(data, RBD.CMP_PAIR_COMPARED_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_PAIR_REFUSED()),
                    str(pc.get("pairs_refused", 0)),
                    _t(data, RBD.CMP_PAIR_REFUSED_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_PAIR_UNEXAMINED()),
                    str(pc.get("pairs_unexamined", 0)),
                    _t(data, RBD.CMP_PAIR_UNEXAMINED_NOTE()),
                ],
                [
                    _t(data, RBD.CMP_PAIR_NOT_ELIGIBLE()),
                    str(pc.get("pairs_not_eligible", 0)),
                    _t(data, RBD.CMP_PAIR_NOT_ELIGIBLE_NOTE()),
                ],
            ])
        if rows:
            w.table(
                [
                    _t(data, RBD.TABLE_COMPARISON()),
                    _t(data, RBD.TABLE_COUNT()),
                    _t(data, RBD.TABLE_STATUS_COL()),
                ],
                rows, [0.52, 0.14, 0.34])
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
                _t(
                    data,
                    RBD.CMP_DISTINCT(
                        rows=current_comparison_count, claims=distinct_claims
                    ),
                ),
                size=8.4, color=MUTED, gap=4,
            )
        by_scope = comparisons.get("by_current_scope") or {}
        if (
            current_comparison_count
            and int(by_scope.get("type_level") or 0) == current_comparison_count
        ):
            w.text(
                _t(data, RBD.CMP_TYPELEVEL()),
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
                stale_note = _t(data, RBD.CMP_STALE_NOTE_SINGLE())
            elif stale_n > 1:
                stale_note = _t(data, RBD.CMP_STALE_NOTE_PLURAL(n=stale_n))
            else:
                stale_note = ""
            intro = (
                _t(data, RBD.CMP_ENUM_SINGLE())
                if total_n == 1
                else _t(data, RBD.CMP_ENUM_ALL(n=total_n))
            )
            current_phrase = (
                _t(data, RBD.CMP_CURRENT_SINGLE(n=current_n))
                if current_n == 1
                else _t(data, RBD.CMP_CURRENT_PLURAL(n=current_n))
            )
            included_phrase = (
                _t(data, RBD.CMP_INCLUDED_SINGLE(n=included_n))
                if included_n == 1
                else _t(data, RBD.CMP_INCLUDED_PLURAL(n=included_n))
            )
            w.text(
                _t(
                    data,
                    RBD.CMP_ENUM_TAIL(
                        intro=intro,
                        current=current_phrase,
                        included=included_phrase,
                    ),
                )
                + stale_note,
                size=8.4, color=MUTED, gap=6,
            )
            if omitted:
                w.text(
                    _t(
                        data,
                        RBD.CMP_OMITTED(n=omitted, total=len(detail_items)),
                    ),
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
                        _pres(locale, "state", state)
                        if state != "other"
                        else _t(data, RBD.CMP_OTHER())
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
                        _pres(locale, "groupnote", group_key),
                        size=8.2, color=MUTED, gap=4,
                    )
                    for item in state_items:
                        w.key_values(_cmp_detail_pairs(item, locale))

            _render_comparison_states(included_current)
            if included_stale:
                w.heading(
                    _t(data, RBD.CMP_STALE_HEADING(n=len(included_stale)))
                )
                w.text(
                    _t(data, RBD.CMP_STALE_TEXT()),
                    size=8.2, color=MUTED, gap=4,
                )
                for item in included_stale:
                    w.key_values(_cmp_detail_pairs(item, locale))
        else:
            w.text(
                _t(data, RBD.CMP_NONE()),
                size=8.4, color=MUTED, gap=6,
            )

    # Phase 22 package/reference review (read-only projection over the same run)
    _package_review_section(w, data, options, renderer, fonts, detailed=True)

    # AI/provider provenance and contribution, separate from engineering evidence
    _ai_section(w, data)

    # Niðurstöður eftir flokkum
    _issue_group_section(w, data, detailed=True, locale=locale)
    _issue_occurrence_index_section(w, data, locale=locale)

    # EV-15B-3a: say once, before the finding groups, how many findings still
    # render Icelandic (no stored English text exists for them).
    english_notice = _english_notice(data)
    if english_notice:
        w.text(english_notice, size=8.4, color=MUTED, gap=6)

    any_included = False
    for key in GROUP_ORDER:
        if not groups.get(key):
            continue
        items = data["groups"][key]
        any_included = any_included or bool(items)
        w.heading(
            _t(data, _GROUP_TITLES_EN[key]())
            if english
            else GROUP_TITLES_IS[key]
        )
        w.text(
            _t(data, _GROUP_NOTES_EN[key]())
            if english
            else GROUP_NOTE_IS[key],
            size=8.6, color=MUTED, gap=6,
        )
        if not items:
            w.text(
                _t(data, RBD.GROUP_EMPTY()), size=8.6, color=MUTED, gap=6
            )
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
                    _t(data, RBD.GROUP_OCCURRENCES(n=occurrence_count)),
                    size=8.0, color=MUTED, gap=4,
                )

    if not any_included:
        w.callout(_t(data, RBD.GROUP_NONE_IN_SCOPE()))

    # Takmarkanir
    w.heading(_t(data, RBD.HEADING_LIMITATIONS()))
    for line in data.get("limitations", []):
        w.text("- " + line, size=8.6, color=INK, gap=2)
    w.y += 6
    w.callout(_t(data, RBD.DISCLAIMER()))

    _finish_report(w, data, options, generated_at, revision, report_kind)
    return w.doc


def _incl(value: bool, locale: str = "is") -> str:
    return _t(locale, RBD.INCL_YES() if value else RBD.INCL_NO())


#: Human-readable scope name for each preset, used only when the *resolved*
#: inclusion set matches that preset exactly.
_SCOPE_PRESET_LABELS = {
    "confirmed": "staðfestar niðurstöður",
    "reviewed": "yfirfarnar niðurstöður",
    "reviewed_incl_stale": "yfirfarnar niðurstöður, þ.m.t. úreltar",
    "all": "allar niðurstöður",
}
_SCOPE_PRESET_LABELS_EN = {
    "confirmed": RBD.SCOPE_PRESET_CONFIRMED,
    "reviewed": RBD.SCOPE_PRESET_REVIEWED,
    "reviewed_incl_stale": RBD.SCOPE_PRESET_REVIEWED_INCL_STALE,
    "all": RBD.SCOPE_PRESET_ALL,
}

#: Per-group wording for the honest fallback, in report order.
_SCOPE_GROUP_LABELS = (
    ("confirmed", "staðfestar niðurstöður"),
    ("investigation", "niðurstöður til frekari rannsóknar"),
    ("unreviewed", "óyfirfarnar niðurstöður"),
    ("rejected", "hafnaðar/leystar niðurstöður"),
    ("stale", "úreltar niðurstöður"),
)
_SCOPE_GROUP_LABELS_EN = (
    ("confirmed", RBD.SCOPE_GROUP_CONFIRMED),
    ("investigation", RBD.SCOPE_GROUP_INVESTIGATION),
    ("unreviewed", RBD.SCOPE_GROUP_UNREVIEWED),
    ("rejected", RBD.SCOPE_GROUP_REJECTED),
    ("stale", RBD.SCOPE_GROUP_STALE),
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
    english = normalize_locale(options.locale) == "en"
    for name, defaults in options._SCOPE_DEFAULTS.items():
        if all(bool(groups[key]) == bool(defaults[key]) for key in defaults):
            if english:
                factory = _SCOPE_PRESET_LABELS_EN.get(name)
                return factory().render("en") if factory is not None else name
            return _SCOPE_PRESET_LABELS.get(name, name)
    pairs = (
        ((key, factory().render("en")) for key, factory in _SCOPE_GROUP_LABELS_EN)
        if english
        else _SCOPE_GROUP_LABELS
    )
    parts = [label for key, label in pairs if groups.get(key)]
    if parts:
        return ", ".join(parts)
    return _t(options.locale, RBD.SCOPE_EMPTY())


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
    english = _locale_of(options) == "en"
    report_kind = normalize_report_kind(options.report_kind)
    title = title or options.report_title or (
        _t(options, _REPORT_TITLES_EN[report_kind]())
        if english
        else REPORT_KIND_TITLES_IS[report_kind]
    )
    subtitle = subtitle or (
        _t(options, _REPORT_SUBTITLES_EN[report_kind]())
        if english
        else REPORT_KIND_SUBTITLES_IS[report_kind]
    )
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
        scope_lines = w.wrap(
            _t(options, RCV.SCOPE_LINE(scope=_scope_label(options))),
            CONTENT_W, 10.5,
        )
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
    w.text(
        project.get("name") or _t(options, RCV.PROJECT_UNNAMED()),
        size=18, bold=True, gap=2,
    )
    meta = []
    if project.get("number"):
        meta.append(_t(options, RCV.PROJECT_NUMBER(number=project["number"])))
    if project.get("discipline"):
        meta.append(
            _t(options, RCV.PROJECT_DISCIPLINE(discipline=project["discipline"]))
        )
    if project.get("stage"):
        meta.append(_t(options, RCV.PROJECT_STAGE(stage=project["stage"])))
    if meta:
        w.text(" · ".join(meta), size=11, color=MUTED, gap=10)
    w.y += 4

    ds = data["drawing_set"]
    w.table(
        [
            _t(options, RCV.TABLE_PROPERTY()),
            _t(options, RCV.TABLE_VALUE()),
        ],
        [
            [_t(options, RCV.ROW_REVISION()), revision],
            [_t(options, RCV.ROW_DATE()), generated_at],
            [
                _t(options, RCV.ROW_RUN()),
                data.get("run_id") or "—",
            ],
            [
                _t(options, RCV.ROW_AUTHOR()),
                options.generated_by or "—",
            ],
            [_t(options, RCV.ROW_FILES()), str(ds["file_count"])],
            [_t(options, RCV.ROW_PAGES()), str(ds["page_count"])],
            [
                _t(options, RCV.ROW_INCLUDED()),
                str(len(data["included"])),
            ],
        ],
        [0.42, 0.58],
    )
    w.callout(_t(options, RBD.DISCLAIMER()))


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


def _comparison_subject(item: dict, *, locale: str = "is") -> str:
    if item.get("scope") == "duplicate_submission_type_level":
        direction = item.get("direction")
        suffix = (
            f" ({_pres(locale, 'direction', str(direction))})"
            if direction and str(direction) not in ("not_applicable", "none")
            else ""
        )
        return f"{_t(locale, RFD.SUBJECT_DUPLICATE())}{suffix}"
    element = (
        item.get("element_identifier")
        or (item.get("source_evidence") or {}).get("element_identifier")
    )
    if not element:
        prop = item.get("property_name") or (item.get("source_evidence") or {}).get("property_name")
        element = _pres(locale, "property", prop) if prop else None
    if not element:
        element = _pres(locale, "ctype", item.get("comparison_type"))
    if not element or element == "–":
        element = _t(locale, RFD.SUBJECT_UNKNOWN())
    direction = item.get("direction")
    if direction and str(direction) not in ("not_applicable", "none"):
        return f"{element} ({_pres(locale, 'direction', str(direction))})"
    return str(element)


def _comparison_subject_rows(
    comparisons: dict, *, locale: str = "is"
) -> list[dict]:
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
        key = _comparison_subject(item, locale=locale)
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
        source = _cmp_side_label(item, "source", locale)
        target = _cmp_side_label(item, "target", locale)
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


def _finding_category_rows(data: dict, *, locale: str = "is") -> list[dict]:
    english = normalize_locale(locale) == "en"
    rows: dict[str, dict] = {}
    for item in data.get("included") or []:
        bucket = str(item.get("group") or item.get("review_status") or "").lower()
        if bucket not in ("unreviewed", "investigation", "confirmed"):
            continue
        category = item.get("category") or item.get("rule_id") or _t(
            locale, RPC.CATEGORY_UNKNOWN()
        )
        entry = rows.setdefault(
            category,
            {"category": category, "label": None, "count": 0, "unreviewed": 0,
             "investigation": 0, "confirmed": 0, "example": None},
        )
        entry["count"] += 1
        entry[bucket] += 1
        if entry["label"] is None:
            factory = RPC.FINDING_CATEGORY.get(str(category).lower())
            entry["label"] = (
                item.get("title_en") if english else item.get("title_is")
            ) or _t(locale, (factory or RPC.CATEGORY_OTHER)())
        if entry["example"] is None:
            entry["example"] = (
                (item.get("summary_en") if english else item.get("summary_is"))
                or (item.get("title_en") if english else item.get("title_is"))
            )
    for entry in rows.values():
        if entry["label"]:
            continue
        english_label = RPC.FINDING_CATEGORY.get(
            str(entry["category"]).lower()
        )
        entry["label"] = _t(
            locale, english_label() if english_label else RPC.CATEGORY_OTHER()
        )
    return sorted(rows.values(), key=lambda row: (-row["count"], row["category"]))


def _count_is(value: Any, *, locale: str = "is") -> str:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return "0"
    grouped = f"{number:,}"
    if normalize_locale(locale) == "en":
        return grouped
    return grouped.replace(",", ".")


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


def _issue_group_rows(
    data: dict, included_keys: set[str] | None = None, *, locale: str = "is"
) -> list[dict]:
    """Read-only rows for the distinct-issue table. Never used as findings."""

    english = normalize_locale(locale) == "en"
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
        category = group.get("category") or ""
        category_fallback = RPC.FINDING_CATEGORY.get(category)
        short = RPC.ISSUE_CATEGORY_SHORT.get(category)
        review_state = group.get("review_state") or ""
        category_label = (
            _t(locale, (short or category_fallback or RPC.CATEGORY_OTHER)())
            if english
            else (
                _ISSUE_CATEGORY_SHORT_IS.get(category)
                or _FINDING_CATEGORY_LABELS_IS.get(
                    category, group.get("category") or "Annar flokkur"
                )
            )
        )
        rows.append(
            {
                "issue_key": group.get("issue_key"),
                "label": (
                    (group.get("subject_en") or group.get("title_en"))
                    if english
                    else (group.get("subject_is") or group.get("title_is"))
                )
                or _t(locale, RFD.ISSUE_MATTER_FALLBACK()),
                "title": group.get("title_en") if english else group.get("title_is"),
                "category": group.get("category"),
                "category_label": category_label,
                "issue_class": group.get("issue_class"),
                "issue_class_label": _vocab(
                    locale,
                    RPC.ISSUE_CLASS,
                    group.get("issue_class"),
                    _ISSUE_CLASS_IS.get(
                        group.get("issue_class") or "", "Óflokkað"
                    ),
                    RPC.ISSUE_CLASS_UNCLASSIFIED().render("en"),
                ),
                "occurrences": occurrences,
                "total_occurrences": int(group.get("occurrence_count") or 0),
                "affected_drawings": int(group.get("affected_drawing_count") or 0),
                "affected_source_documents": int(
                    len(group.get("affected_source_documents") or ())
                ),
                "review_state": group.get("review_state"),
                "review_label": _vocab(
                    locale,
                    RPC.REVIEW_STATUS,
                    review_state,
                    REVIEW_STATUS_IS.get(review_state, "Blandað"),
                    RPC.REVIEW_STATUS_MIXED().render("en"),
                ),
                "current": int(group.get("current_count") or 0),
                "stale": int(group.get("stale_count") or 0),
                "package_context": (
                    group.get("package_context_en")
                    if english
                    else group.get("package_context")
                ),
            }
        )
    return rows


def _issue_occurrence_index_section(
    w: "_Writer", data: dict, *, locale: str | None = None
) -> None:
    """A compact, complete index of every repeated-group occurrence.

    The detailed narrative is shown once per distinct issue; this index keeps
    every occurrence's finding id, source document, target, review state and
    staleness visible. Full evidence remains available in the review workspace.
    """

    locale = locale or _locale_of(data)
    english = normalize_locale(locale) == "en"
    items = [
        item
        for item in data.get("included") or []
        if int(item.get("issue_occurrence_count") or 1) > 1
    ]
    if not items:
        return
    groups = data.get("issue_group_by_key") or {}
    w.heading(
        _t(locale, RFD.OCC_HEADING(n=_count_is(len(items), locale=locale))),
        size=11,
    )
    w.text(
        _t(locale, RFD.OCC_INTRO()),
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
        label = (
            (group.get("subject_en") or group.get("title_en") or item.get("title_en"))
            if english
            else (group.get("subject_is") or group.get("title_is") or item.get("title_is"))
        ) or _t(locale, RFD.OCC_MATTER_FALLBACK())
        target = (
            (((item.get("evidence") or {}).get("target")) or {}).get(
                "drawing_identifier"
            )
            or (((item.get("evidence") or {}).get("target")) or {}).get(
                "display_identifier"
            )
            or "–"
        )
        rows.append([
            f"#{item.get('finding_id')}",
            str(label)[:54],
            str(item.get("source_identifier") or "–")[:36],
            str(target)[:28],
            _vocab(
                locale,
                RPC.REVIEW_STATUS,
                item.get("review_status"),
                REVIEW_STATUS_IS.get(item.get("review_status") or "", "Óyfirfarið"),
                RPC.REVIEW_STATUS_ROW().render("en"),
            ),
            _t(locale, RFD.OCC_STALE_YES()) if item.get("machine_stale") else "–",
        ])
    w.table(
        [
            _t(locale, RFD.OCC_TABLE_NUMBER()),
            _t(locale, RFD.OCC_TABLE_MATTER()),
            _t(locale, RFD.OCC_TABLE_ORIGIN()),
            _t(locale, RFD.OCC_TABLE_TARGET()),
            _t(locale, RFD.OCC_TABLE_STATUS()),
            _t(locale, RFD.OCC_TABLE_STALE()),
        ],
        rows,
        [0.07, 0.36, 0.25, 0.16, 0.10, 0.06],
        size=7.0,
    )


def _issue_group_section(
    w: "_Writer", data: dict, *, detailed: bool, locale: str | None = None
) -> None:
    locale = locale or _locale_of(data)
    rows = _issue_group_rows(data, locale=locale)
    if not rows:
        return
    included_keys = {
        f"{item.get('kind')}:{item.get('finding_id')}"
        for item in data.get("included") or []
        if item.get("finding_id") is not None
    }
    scoped_rows = _issue_group_rows(
        data, included_keys=included_keys, locale=locale
    )
    if not scoped_rows:
        return
    grouping = data.get("issue_grouping") or {}
    distinct = len(scoped_rows)
    occurrences = sum(row["occurrences"] for row in scoped_rows)
    w.heading(_t(locale, RFD.ISSUE_HEADING()), size=11)
    w.text(
        _t(
            locale,
            RFD.ISSUE_INTRO(
                distinct=_count_is(distinct, locale=locale),
                occurrences=_count_is(occurrences, locale=locale),
            ),
        ),
        size=8.4, color=MUTED, gap=5,
    )
    shown = scoped_rows if detailed else scoped_rows[:25]
    w.table(
        [
            _t(locale, RFD.ISSUE_TABLE_MATTER()),
            _t(locale, RFD.ISSUE_TABLE_CATEGORY()),
            _t(locale, RFD.ISSUE_TABLE_TYPE()),
            _t(locale, RFD.ISSUE_TABLE_OCCURRENCES()),
            _t(locale, RFD.ISSUE_TABLE_DRAWINGS()),
            _t(locale, RFD.ISSUE_TABLE_STATUS()),
        ],
        [
            [
                str(row["label"])[:78],
                str(row["category_label"])[:42],
                row["issue_class_label"],
                _count_is(row["occurrences"], locale=locale),
                _count_is(row["affected_drawings"], locale=locale),
                row["review_label"],
            ]
            for row in shown
        ],
        [0.36, 0.25, 0.12, 0.08, 0.09, 0.10],
        size=7.6,
    )
    if len(scoped_rows) > len(shown):
        w.text(
            _t(
                locale,
                RFD.ISSUE_MORE(n=len(scoped_rows) - len(shown)),
            ),
            size=8.2, color=MUTED,
        )
    roles = (data.get("inventory") or {}).get("document_role_summary") or {}
    compiled = int(roles.get("compiled_or_repeated_candidate") or 0)
    if compiled:
        w.text(
            _t(locale, RFD.ISSUE_COMPILED(n=compiled)),
            size=8.2, color=MUTED,
        )
    if grouping.get("stale_occurrences"):
        w.text(
            _t(
                locale,
                RFD.ISSUE_STALE(
                    n=int(grouping.get("stale_occurrences") or 0)
                ),
            ),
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


def _package_review_summary(w: _Writer, review: dict, *, locale: str = "is") -> None:
    counts = review.get("counts") or {}
    values = (
        int(counts.get("supplied_drawings", 0)),
        int(counts.get("evaluated_reference_records", 0)),
        int(counts.get("review_groups", 0)),
        int(counts.get("references_needing_review", 0)),
        int(counts.get("distinct_targets_not_supplied", 0)),
        int(counts.get("not_supplied_location_count", 0)),
        _package_category_count(review, "referenced_identifier_variant_supplied"),
        int(counts.get("ambiguous_reference_records", 0)),
        int(counts.get("target_view_not_located_records", 0)),
        int(counts.get("source_view_unresolved_records", 0)),
        int(counts.get("accounted_reference_records", 0)),
    )
    rows = [
        [
            _t(locale, label()),
            str(value),
            _t(locale, note()),
        ]
        for (label, note), value in zip(RFD.PKG_SUMMARY_ROWS, values)
    ]
    w.table(
        [ _t(locale, message()) for message in RFD.PKG_SUMMARY_HEADERS ],
        rows,
        [0.46, 0.12, 0.42],
    )


def _drawing_set_group_pairs(group: dict, *, locale: str = "is") -> list[tuple[str, str]]:
    """User-facing reference-group fields, resolved through the shared contract.

    The persisted raw enum values are never rendered here. They remain available
    to the explicitly labelled technical record in the detailed report.
    """
    english = normalize_locale(locale) == "en"
    category_title = (
        group.get("category_title_en") if english else group.get("category_title_is")
    ) or _t(locale, RFD.PKG_UNKNOWN_CATEGORY())
    checked = (group.get("checked_en") if english else group.get("checked_is")) or "—"
    why = (group.get("why_en") if english else group.get("why_is")) or "—"
    resolve = (group.get("resolve_with_en") if english else group.get("resolve_with_is")) or "—"
    return [
        (_t(locale, RFD.PKG_GROUP_TYPE()), str(category_title)),
        (_t(locale, RFD.PKG_GROUP_REFERENCE()), str(group.get("issue_key") or "—")),
        (
            _t(locale, RFD.PKG_GROUP_TARGET()),
            ", ".join(group.get("target_drawing_identifiers") or []) or "—",
        ),
        (
            _t(locale, RFD.PKG_GROUP_TARGET_STATUS()),
            _vocab(
                locale,
                RPC.DRAWING_SET_AVAILABILITY,
                group.get("target_availability"),
                presentation_is.drawing_set_availability_label(
                    group.get("target_availability")
                ),
                RPC.DRAWING_SET_AVAILABILITY["unknown"]().render("en"),
            ),
        ),
        (
            _t(locale, RFD.PKG_GROUP_OCCURRENCES()),
            f"{group.get('occurrence_count', 0)} / {group.get('source_drawing_count', 0)}",
        ),
        (
            _t(locale, RFD.PKG_GROUP_EVIDENCE()),
            _vocab(
                locale,
                RPC.DRAWING_SET_EVIDENCE,
                group.get("evidence_state"),
                presentation_is.drawing_set_evidence_label(group.get("evidence_state")),
                RPC.DRAWING_SET_EVIDENCE["unknown"]().render("en"),
            ),
        ),
        (
            _t(locale, RFD.PKG_GROUP_REVIEW()),
            _vocab(
                locale,
                RPC.DRAWING_SET_REVIEW,
                group.get("review_status"),
                presentation_is.drawing_set_review_status_label(
                    group.get("review_status")
                ),
                RPC.DRAWING_SET_REVIEW["unknown"]().render("en"),
            ),
        ),
        (_t(locale, RFD.PKG_GROUP_CHECKED()), str(checked)),
        (_t(locale, RFD.PKG_GROUP_WHY()), str(why)),
        (_t(locale, RFD.PKG_GROUP_RESOLVE()), str(resolve)),
    ]


def _package_review_section(w: _Writer, data: dict, options: ReportOptions,
                            renderer: _EvidenceRenderer | None, fonts: Fonts, *,
                            detailed: bool) -> None:
    locale = _locale_of(options)
    review = data.get("drawing_set_review") or {}
    w.heading(_t(locale, RFD.PKG_HEADING()))
    if not review.get("available"):
        w.text(
            review.get("reason") or _t(locale, RFD.PKG_UNAVAILABLE()),
            size=8.8, color=MUTED,
        )
        return
    w.text(
        _t(locale, RFD.PKG_INTRO()),
        size=8.6, color=MUTED, gap=5,
    )
    _package_review_summary(w, review, locale=locale)
    counts = review.get("counts") or {}
    w.key_values([
        (_t(locale, RFD.PKG_PRINTED_RECORDS()), str(counts.get("printed_reference_records", 0))),
        (_t(locale, RFD.PKG_CALLOUTS()), str(counts.get("callout_reference_records", 0))),
        (_t(locale, RFD.PKG_OTHER_TEXTS()), str(counts.get("other_printed_reference_records", 0))),
        (_t(locale, RFD.PKG_RESOLVED()), str(counts.get("references_resolved_total", 0))),
        (_t(locale, RFD.PKG_VIEW_LINKS()), str(counts.get("view_links_admitted", 0))),
        (_t(locale, RFD.PKG_OTHER_DISCIPLINES()), _t(locale, RFD.PKG_OTHER_DISCIPLINES_VALUE())),
    ])
    category_rows = _package_category_rows(review)
    if category_rows:
        w.heading(_t(locale, RFD.PKG_CATEGORY_HEADING()), size=11)
        w.table(
            [ _t(locale, message()) for message in RFD.PKG_CATEGORY_TABLE ],
            [
                [
                    (
                        row.get("title_en") if locale == "en" else row.get("title_is")
                    ) or _t(locale, RFD.PKG_UNKNOWN_CATEGORY()),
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
            title = (
                row.get("title_en") if locale == "en" else row.get("title_is")
            ) or _t(locale, RFD.PKG_UNKNOWN_CATEGORY())
            description = (
                row.get("description_en") if locale == "en" else row.get("description_is")
            ) or "—"
            w.text(f"{title}: {description}", size=8.2, color=MUTED, gap=3)

    groups = review.get("groups") or []
    if not groups:
        w.text(_t(locale, RFD.PKG_NO_GROUPS()), size=8.8, color=MUTED)
        return

    if detailed:
        w.heading(_t(locale, RFD.PKG_ALL_GROUPS_HEADING()), size=11)
        w.text(
            _t(locale, RFD.PKG_ALL_GROUPS_INTRO()),
            size=8.2, color=MUTED, gap=4,
        )
        for group in groups:
            w.ensure(70)
            title = (
                group.get("title_en") if locale == "en" else group.get("title_is")
            ) or _t(locale, RFD.PKG_UNKNOWN_GROUP())
            w.text(str(title), size=10.4, bold=True, gap=2)
            w.key_values(_drawing_set_group_pairs(group, locale=locale))
            # Raw enum values remain available for traceability, but every line
            # is explicitly labelled as technical provenance. The user-facing
            # fields above never receive these tokens.
            technical = _t(locale, RPC.TECHNICAL_LABEL())
            w.key_values([
                (technical, _t(locale, RFD.PKG_TECHNICAL_CATEGORY(value=group.get('category') or '—'))),
                (technical, _t(locale, RFD.PKG_TECHNICAL_AVAILABILITY(value=group.get('target_availability') or '—'))),
                (technical, _t(locale, RFD.PKG_TECHNICAL_EVIDENCE(value=group.get('evidence_state') or '—'))),
                (technical, _t(locale, RFD.PKG_TECHNICAL_REVIEW(value=group.get('review_status') or '—'))),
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
                    [ _t(locale, message()) for message in RFD.PKG_OCC_TABLE ],
                    row_values, [0.07, 0.22, 0.19, 0.14, 0.06, 0.17, 0.15], size=7.0,
                )
    else:
        w.heading(_t(locale, RFD.PKG_SAMPLE_HEADING()), size=11)
        w.table(
            [ _t(locale, message()) for message in RFD.PKG_SAMPLE_TABLE ],
            [
                [
                    (
                        group.get("title_en") if locale == "en" else group.get("title_is")
                    ) or _t(locale, RFD.PKG_UNKNOWN_GROUP()),
                    ", ".join(group.get("target_drawing_identifiers") or []) or "—",
                    str(group.get("occurrence_count", 0)),
                    str(group.get("source_drawing_count", 0)),
                ]
                for group in groups[:12]
            ],
            [0.50, 0.26, 0.10, 0.14],
        )
        if len(groups) > 12:
            w.text(
                _t(locale, RFD.PKG_MORE_GROUPS(n=len(groups) - 12)),
                size=8.2, color=MUTED,
            )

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
                group_title = (
                    group.get("title_en") if locale == "en" else group.get("title_is")
                ) or _t(locale, RFD.PKG_UNKNOWN_GROUP())
                caption = _t(
                    locale,
                    RFD.PKG_CAPTION(
                        drawing=source.get("drawing_identifier") or "—",
                        page=_page_label(source.get("page_index")),
                        group=group_title,
                    ),
                )
                rect = w.image(rendered.image_bytes, rendered.img_width, rendered.img_height,
                               caption, max_h=260.0)
                _draw_anchor(w, rendered, rect, info)
                emitted += 1
                break
        if emitted == 0:
            w.text(_t(locale, RFD.PKG_NO_IMAGE()), size=8.2, color=MUTED)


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


def _measurement_subject_note(analysis_cov: dict, locale: str = "is") -> str:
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
        parts.append(_t(locale, RBD.SUBJECT_FEATURE_SPANS(n=feature_spans)))
    if withheld:
        detail = (
            _t(locale, RBD.SUBJECT_WITHHELD_VALUE_DEPENDENT(n=value_dependent))
            if value_dependent
            else ""
        )
        parts.append(_t(locale, RBD.SUBJECT_WITHHELD(n=withheld, detail=detail)))
    engineering = analysis_cov.get("engineering_evidence") or {}
    geometry_first = int(engineering.get("annotations_geometry_first_applied") or 0)
    contradicted = int(engineering.get("annotations_scale_contradicted") or 0)
    if geometry_first:
        parts.append(_t(locale, RBD.SUBJECT_GEOMETRY_FIRST(n=geometry_first)))
    if contradicted:
        parts.append(_t(locale, RBD.SUBJECT_CONTRADICTED(n=contradicted)))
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
    locale = _locale_of(data)
    project = data.get("project") or {}
    run = data.get("run") or {}
    run_detail = data.get("run_detail") or {}
    ds = data.get("drawing_set") or {}
    comparisons = data.get("comparisons") or {}
    review = data.get("drawing_set_review") or {}
    finding_counts = _finding_counts(data)
    subject_rows = _comparison_subject_rows(comparisons, locale=locale)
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
    unavailable_warning = _source_verification_callout(freshness, options)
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
            ["Greiningarhamur", _provider_mode_label(ai, options)],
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

    category_rows = _finding_category_rows(data, locale=locale)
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

    _issue_group_section(w, data, detailed=False, locale=locale)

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
            _chain_member_evidence_block(w, item, locale=locale)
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
            _cross_view_evidence_block(w, item, locale=locale)
        if len(cross_view_items) > 12:
            w.text(
                f"{len(cross_view_items) - 12} frekari samanburður milli "
                "sjónarhorna er í ítarlegu skýrslunni.",
                size=8.2, color=MUTED,
            )

    if review.get("available"):
        w.heading("Teikningasafn og pakkaþekja", size=11)
        _package_review_summary(w, review, locale=locale)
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
                    f"{_comparison_subject(item, locale=locale)} · {_cmp_side_label(item, 'source', locale)} → "
                    f"{_cmp_side_label(item, 'target', locale)}",
                    size=9.0, bold=True, gap=2,
                )
                w.text(
                    _pres(
                        locale,
                        "state",
                        _cmp_text(item.get("comparison_state")),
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


def _chain_member_evidence_block(
    w: _Writer, item: dict, *, locale: str = "is"
) -> bool:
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
        _t(locale, RFD.CM_HEADING()),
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
            (
                _t(locale, RFD.CM_MEMBER()),
                _t(locale, RFD.CM_MM(value=member_value)),
            ),
            (
                _t(locale, RFD.CM_MEMBER_DRAWN()),
                _t(locale, RFD.CM_MM(value=_mm_display(member.get("geometric_mm")))),
            ),
            (
                _t(locale, RFD.CM_OVERALL()),
                _t(locale, RFD.CM_MM(value=overall_value)),
            ),
            (
                _t(locale, RFD.CM_SUM()),
                _t(
                    locale,
                    RFD.CM_MM(
                        value=_mm_display(overall.get("geometric_sum_mm"))
                    ),
                ),
            ),
        ]
    )
    w.text(
        _t(locale, RFD.CM_NOTE()),
        size=8.4,
        color=MUTED,
        gap=4,
    )
    return True


def _cross_view_evidence_block(
    w: _Writer, item: dict, *, locale: str = "is"
) -> bool:
    """Render the exact two-view evidence without truncating headings/values.

    The block uses wrapped paragraphs rather than a fixed-width table so a long
    printed view heading cannot be clipped, and it never invents a value: both
    readings and both chain keys come from the persisted comparison.
    """

    cv = item.get("cross_view") or {}
    if not isinstance(cv, dict) or not cv:
        return False
    english = normalize_locale(locale) == "en"
    source = cv.get("source") or {}
    target = cv.get("target") or {}
    property_name = str(cv.get("property_name") or "")
    if english:
        factory = RFD.CV_PROPERTY.get(property_name)
        property_label = factory().render("en") if factory else (property_name or "—")
    else:
        property_label = _CROSS_VIEW_PROPERTY_IS.get(property_name) or property_name or "—"
    element = str(cv.get("element_identifier") or "—")
    drawing = str(cv.get("drawing_identifier") or "—")
    page = _page_label(cv.get("page_index"))
    source_heading = str(
        source.get("view_heading") or source.get("view_key")
        or _t(locale, RFD.CV_SIDE_FALLBACK_1())
    )
    target_heading = str(
        target.get("view_heading") or target.get("view_key")
        or _t(locale, RFD.CV_SIDE_FALLBACK_2())
    )
    w.ensure(40)
    w.text(
        _t(locale, RFD.CV_HEADING()),
        size=9.2, bold=True, color=ACCENT, gap=2,
    )
    w.text(
        _t(
            locale,
            RFD.CV_SUBJECT(
                element=element,
                property=property_label,
                direction=cv.get("direction") or "—",
            ),
        ),
        size=8.6, gap=2,
    )
    drawing_line = _t(locale, RFD.CV_DRAWING(drawing=drawing, page=page))
    if cv.get("rel_path"):
        drawing_line += _t(locale, RFD.CV_FILE(path=cv.get("rel_path")))
    w.text(drawing_line, size=8.6, gap=2)
    for label, heading, side in (
        (_t(locale, RFD.CV_SIDE_1()), source_heading, source),
        (_t(locale, RFD.CV_SIDE_2()), target_heading, target),
    ):
        coordinates = ""
        if side.get("pdf_x") is not None and side.get("pdf_y") is not None:
            coordinates = _t(
                locale,
                RFD.CV_COORDS(
                    x=float(side["pdf_x"]),
                    y=float(side["pdf_y"]),
                ),
            )
        chain = side.get("chain_key")
        side_text = _t(
            locale,
            RFD.CV_SIDE_TEXT(
                label=label,
                heading=heading,
                reading=_reading_text(side),
                coordinates=coordinates,
            ),
        )
        if chain:
            side_text += _t(locale, RFD.CV_CHAIN(chain=str(chain)[:12]))
        w.text(side_text, size=8.6, gap=2)
    consistency = (
        _t(locale, RFD.CV_CONSISTENT())
        if cv.get("attribution_consistent")
        else _t(locale, RFD.CV_WARNING())
    )
    w.text(
        consistency + _t(locale, RFD.CV_NOTE()),
        size=8.4, color=MUTED, gap=4,
    )
    return True


def _revision_pair_evidence_block(
    w: _Writer, item: dict, *, locale: str = "is"
) -> bool:
    """Render the two explicit revisions and their exact readings.

    The block never asserts which revision is newer and never turns a changed
    value into a confirmed defect. Both revision identities, values, units,
    drawing identity, page, coordinates and chain keys come from the persisted
    comparison/finding projection.
    """

    pair = item.get("revision_pair") or {}
    if not isinstance(pair, dict) or not pair:
        return False
    english = normalize_locale(locale) == "en"
    source = pair.get("source") or {}
    target = pair.get("target") or {}
    property_name = str(pair.get("property_name") or "")
    if english:
        factory = RFD.CV_PROPERTY.get(property_name)
        property_label = factory().render("en") if factory else (property_name or "—")
    else:
        property_label = _CROSS_VIEW_PROPERTY_IS.get(property_name) or property_name or "—"
    element = str(pair.get("element_identifier") or "—")
    base = str(pair.get("base_identifier") or "—")
    w.ensure(44)
    w.text(
        _t(locale, RFD.RP_HEADING()),
        size=9.2, bold=True, color=ACCENT, gap=2,
    )
    w.text(
        _t(
            locale,
            RFD.CV_SUBJECT(
                element=element,
                property=property_label,
                direction=pair.get("direction") or "—",
            ),
        ),
        size=8.6, gap=2,
    )
    w.text(_t(locale, RFD.RP_BASE(base=base)), size=8.6, gap=2)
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
            _t(locale, RFD.RP_IDENTITY_OK())
            if ambiguity_checked and not competing
            else _t(locale, RFD.RP_IDENTITY_AMBIGUOUS())
        )
        w.text(
            _t(
                locale,
                RFD.RP_IDENTITY(
                    left=left_printed,
                    right=right_printed,
                    a=identity_source.get("agreement") or "—",
                    b=identity_target.get("agreement") or "—",
                    note=identity_note,
                ),
            ),
            size=8.6, gap=2,
        )
    for label, side in (
        (_t(locale, RFD.RP_SIDE_1()), source),
        (_t(locale, RFD.RP_SIDE_2()), target),
    ):
        side_text = _t(
            locale,
            RFD.RP_SIDE_TEXT(
                label=label,
                revision=side.get("revision") or "—",
                reading=_reading_text(side),
                page=_page_label(side.get("page_index")),
            ),
        )
        if side.get("rel_path"):
            side_text += _t(locale, RFD.CV_FILE(path=side.get("rel_path")))
        if side.get("pdf_x") is not None and side.get("pdf_y") is not None:
            side_text += _t(
                locale,
                RFD.CV_COORDS(
                    x=float(side["pdf_x"]),
                    y=float(side["pdf_y"]),
                ),
            )
        chain = side.get("chain_key")
        if chain:
            side_text += _t(locale, RFD.CV_CHAIN(chain=str(chain)[:12]))
        w.text(side_text, size=8.6, gap=2)
    delta_value = pair.get("delta")
    if isinstance(delta_value, (int, float)):
        unit = str(source.get("unit") or target.get("unit") or "mm")
        w.text(
            _t(
                locale,
                RFD.RP_DELTA(n=f"{abs(float(delta_value)):g}", unit=unit),
            ),
            size=8.6, gap=2,
        )
    order_note = (
        _t(locale, RFD.RP_ORDER_UNKNOWN())
        if not pair.get("revision_order_known")
        else _t(locale, RFD.RP_ORDER_KNOWN())
    )
    attribution = (
        _t(locale, RFD.RP_ATTR_CONSISTENT())
        if pair.get("attribution_consistent")
        else _t(locale, RFD.RP_ATTR_WARNING())
    )
    w.text(
        order_note + " " + attribution + _t(locale, RFD.RP_NOTE()),
        size=8.4, color=MUTED, gap=4,
    )
    return True


def _finding_block(w: _Writer, item: dict, data: dict, options: ReportOptions,
                   renderer: _EvidenceRenderer | None, fonts: Fonts) -> None:
    locale = _locale_of(options)
    w.ensure(64)
    sev = _vocab(
        locale,
        RPC.SEVERITY,
        item.get("severity"),
        SEVERITY_IS.get(item.get("severity"), "Óþekkt alvarleiki"),
        RPC.SEVERITY_UNKNOWN().render("en"),
    )
    conf = _vocab(
        locale,
        RPC.CONFIDENCE,
        item.get("confidence"),
        CONFIDENCE_IS.get(item.get("confidence"), "Óþekkt gæðastig"),
        RPC.CONFIDENCE_UNKNOWN().render("en"),
    )
    status = _vocab(
        locale,
        RPC.REVIEW_STATUS,
        item.get("review_status"),
        REVIEW_STATUS_IS.get(item.get("review_status"), "Óþekkt yfirferðarstaða"),
        RPC.REVIEW_STATUS_UNKNOWN().render("en"),
    )
    origin = item.get("origin")
    is_native_comparison = origin in {
        "native_dimension_comparison",
        "v1_ocr_assisted_comparison",
        "v2_deterministic_comparison",
    }
    kind_message = (
        RFD.FIND_KIND_V1_OCR()
        if origin == "v1_ocr_assisted_comparison"
        else RFD.FIND_KIND_V1()
        if origin == "native_dimension_comparison"
        else RFD.FIND_KIND_V2()
        if origin == "v2_deterministic_comparison"
        else RFD.FIND_KIND_PHASE3()
        if item["kind"] == "phase3_finding"
        else RFD.FIND_KIND_PHASE4()
    )
    kind_is = _t(locale, kind_message)
    # The finding's classification comes from a deterministic rule for a Phase 3
    # finding and from the vision model for a Phase 4 finding. Name the actual
    # provenance so a deterministic finding is never called an AI proposal.
    origin_is = _t(
        locale,
        RFD.FIND_ORIGIN_MECHANICAL()
        if item["kind"] == "phase3_finding" or is_native_comparison
        else RFD.FIND_ORIGIN_AI(),
    )
    header = _t(
        locale,
        RFD.FIND_HEADER(
            id=item["finding_id"], kind=kind_is, rule=item.get("rule_id") or "—"
        ),
    )
    w.ensure(30)
    w.page.draw_rect(w.fitz.Rect(MARGIN_L, w.y, PAGE_W - MARGIN_R, w.y + 20),
                     color=None, fill=(0.94, 0.96, 0.99))
    fonts.insert(w.page, (MARGIN_L + 6, w.y + 13.5), header,
                 fontname=fonts.bold_name, fontsize=9.6, color=ACCENT)
    w.y += 26

    w.key_values([
        (
            _t(locale, RFD.FIND_CATEGORY_LABEL(origin=origin_is)),
            _vocab(
                locale,
                RPC.CATEGORY,
                item.get("category"),
                CATEGORY_IS.get(item.get("category"), "Annar flokkur"),
            ),
        ),
        (_t(locale, RFD.FIND_SEVERITY_LABEL(origin=origin_is)), sev),
        (_t(locale, RFD.FIND_CONFIDENCE_LABEL(origin=origin_is)), conf),
        (_t(locale, RFD.FIND_STATUS_LABEL()), status),
    ])
    w.text(_finding_text(options, item, "title") or "—", size=11, bold=True, gap=2)
    summary = _finding_text(options, item, "summary")
    if summary:
        w.text(summary, size=9.2, gap=3)
    detail = _finding_text(options, item, "detail")
    if detail:
        # ``localize_finding_detail`` localises an Icelandic marker token only; it
        # must not be applied to the English rendering of the same text.
        if detail == item.get("detail_is"):
            detail = presentation_is.localize_finding_detail(detail)
        w.text(detail, size=9.0, color=(0.2, 0.22, 0.26), gap=3)
    _cross_view_evidence_block(w, item, locale=locale)
    _chain_member_evidence_block(w, item, locale=locale)
    _revision_pair_evidence_block(w, item, locale=locale)
    if item.get("duplicate_claims"):
        w.text(
            _t(locale, RFD.FIND_DUPLICATE_CLAIMS()),
            size=8.4, color=MUTED, gap=3,
        )
    uncertainty = _finding_text(options, item, "uncertainty")
    if uncertainty:
        w.text(
            _t(locale, RFD.FIND_UNCERTAINTY(text=uncertainty)),
            size=8.6, color=MUTED, gap=4,
        )

    # Human review
    if item.get("reviewed_by") or item.get("reviewed_at") or item.get("review_note"):
        w.text(
            _t(locale, RFD.FIND_HUMAN_HEADING()),
            size=9.2, bold=True, color=ACCENT, gap=2,
        )
        w.key_values([
            (_t(locale, RFD.FIND_REVIEWER()), item.get("reviewed_by") or "—"),
            (
                _t(locale, RFD.FIND_REVIEW_TIME()),
                _format_date(item.get("reviewed_at") or ""),
            ),
        ])
        w.text(
            _t(locale, RFD.FIND_NOTE(note=item.get("review_note") or "—")),
            size=8.8, gap=4,
        )

    # Evidence references (text)
    _evidence_text(w, item, locale=locale)

    # Evidence excerpts (images)
    if options.include_evidence and renderer is not None:
        _evidence_images(w, item, renderer, locale=locale)

    # Review history
    if options.include_history:
        key = f"{item['kind']}:{item['finding_id']}"
        events = (data.get("history_by_key") or {}).get(key) or []
        w.text(
            _t(locale, RFD.FIND_HISTORY_HEADING()),
            size=9.2, bold=True, color=ACCENT, gap=2,
        )
        if not data["review_history"].get("audit_events_available"):
            w.text(
                _t(locale, RFD.FIND_HISTORY_UNAVAILABLE()),
                size=8.4, color=MUTED,
            )
        elif not events:
            w.text(_t(locale, RFD.FIND_HISTORY_NONE()), size=8.4, color=MUTED)
        else:
            rows = [[
                _format_date(e.get("reviewed_at") or ""),
                _vocab(
                    locale,
                    RPC.REVIEW_STATUS,
                    e.get("new_status"),
                    REVIEW_STATUS_IS.get(e.get("new_status"), "Óþekkt yfirferðarstaða"),
                    RPC.REVIEW_STATUS_UNKNOWN().render("en"),
                ),
                e.get("reviewed_by") or "—",
                e.get("note") or "",
            ] for e in events]
            w.table(
                [ _t(locale, message()) for message in RFD.FIND_HISTORY_TABLE ],
                rows, [0.22, 0.16, 0.20, 0.42], size=7.6,
            )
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


def _evidence_text(w: _Writer, item: dict, *, locale: str = "is") -> None:
    english = normalize_locale(locale) == "en"
    ev = item.get("evidence") or {}
    sides = []
    for key in ("source_locations", "target_locations"):
        for side in ev.get(key) or []:
            if key == "target_locations" and not side.get("observed_evidence", True):
                role = _t(locale, RPC.EVIDENCE_ROLE_REFERENCE())
            elif key == "target_locations":
                role = _t(locale, RPC.EVIDENCE_ROLE_TARGET())
            else:
                role = _t(locale, RPC.EVIDENCE_ROLE_SOURCE())
            sides.append((role, side))
    if not sides:
        return
    w.text(
        _t(locale, RFD.EV_HEADING()), size=9.2, bold=True,
        color=ACCENT, gap=2,
    )
    rows = []
    for role, side in sides:
        loc = side.get("location") or {}
        pdf = side.get("pdf") or {}
        resolution = side.get("reference_resolution") or {}
        observed = bool(side.get("observed_evidence", True))
        if observed:
            role_key = str(side.get("evidence_role") or "evidence")
            kind = _vocab(
                locale,
                RPC.EVIDENCE_KIND,
                role_key,
                _EVIDENCE_KIND_IS.get(role_key, role_key),
                role_key,
            )
            location_state = _vocab(
                locale,
                RPC.EVIDENCE_STATUS,
                loc.get("status"),
                EVIDENCE_STATUS_IS.get(
                    loc.get("status"), loc.get("status") or "—"
                ),
                loc.get("status") or "—",
            )
        else:
            kind = _t(locale, RPC.EVIDENCE_KIND_CONTEXT())
            if english:
                location_state = (
                    resolution.get("label_en")
                    or EVIDENCE_STATUS_IS.get(
                        loc.get("status"), loc.get("status") or "—"
                    )
                )
            else:
                location_state = (
                    resolution.get("label_is")
                    or EVIDENCE_STATUS_IS.get(
                        loc.get("status"), loc.get("status") or "—"
                    )
                )
            if not resolution.get("pdf_available"):
                location_state = _t(
                    locale, RFD.EV_NO_PDF(location=location_state)
                )
        rows.append([
            role,
            kind,
            side.get("drawing_identifier") or "—",
            _basename(pdf.get("rel_path") or "") or "—",
            _page_label(side.get("page_index")),
            location_state,
            (loc.get("source_text") or "")[:70] or "—",
        ])
    w.table(
        [ _t(locale, message()) for message in RFD.EV_TABLE ],
        rows, [0.09, 0.13, 0.19, 0.13, 0.05, 0.17, 0.24], size=7.2,
    )
    if any(not bool(s.get("observed_evidence", True)) for _r, s in sides):
        w.text(
            _t(locale, RFD.EV_NOTE()),
            size=7.8, color=MUTED, gap=3,
        )


def _evidence_images(
    w: _Writer, item: dict, renderer: _EvidenceRenderer, *, locale: str = "is"
) -> None:
    ev = item.get("evidence") or {}
    for role, key, label in (
        ("source", "source_locations", _t(locale, RPC.EVIDENCE_ROLE_SOURCE())),
        ("target", "target_locations", _t(locale, RPC.EVIDENCE_ROLE_TARGET())),
    ):
        for side in ev.get(key) or []:
            if not side.get("observed_evidence", True):
                continue
            info = renderer.render_side(side)
            if not info:
                continue
            rendered = info["rendered"]
            pdf = side.get("pdf") or {}
            drawing = side.get("drawing_identifier") or _basename(pdf.get("rel_path") or "")
            status = _vocab(
                locale,
                RPC.EVIDENCE_STATUS,
                info["status"],
                EVIDENCE_STATUS_IS.get(info["status"], info["status"]),
                info["status"],
            )
            caption = _t(
                locale,
                RFD.EV_IMAGE_CAPTION(
                    label=label,
                    drawing=drawing,
                    page=_page_label(side.get("page_index")),
                    status=status,
                    file=_basename(pdf.get("rel_path") or ""),
                ),
            )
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
