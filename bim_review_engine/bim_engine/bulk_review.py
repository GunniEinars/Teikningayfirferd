"""CONSTRUCTION REVIEW-9 — bulk drawing-set issue grouping and source roles.

This module is a **read-only presentation projection**. It does not create,
delete, close or re-review findings, does not change any rule, comparison,
evidence stage or source file, and does not exclude a document from analysis.

It answers two product questions that the per-finding storage already contains
but the review contract did not expose:

1. **Which distinct review issues do the findings represent?**
   One issue is a deterministic key over the rule, category, project/source
   scope and the rule's *structured* subject (for example an identifier plus its
   exact target set). Message text is never an identity. Findings that differ in
   project, category, rule, revision/relationship subject or exact target set
   never merge.

2. **What role does each source document play in the package?**
   Individual drawing, compiled/repeated representation, multi-page document,
   unidentified or uncertain. The role is inferred from persisted page/identity
   overlap, never from a filename. Nothing is excluded automatically.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    CAT_DIMENSION_CHAIN,
    CAT_DUPLICATE,
    CAT_FOUNDATION_PAD,
    CAT_IDENTITY,
    CAT_MARKER_TARGET,
    CAT_NUMBERING,
    CAT_OCR_DOCUMENTARY,
    CAT_OPENING_SCHEDULE,
    CAT_RELATIONSHIP,
    CAT_SECTION_DETAIL,
    CAT_SET,
    CAT_UNRESOLVED,
    SEVERITY_LEVELS,
    SEV_CRITICAL,
    SEV_INQUIRY,
    SEV_WARNING,
    VCAT_DIMENSION_CONFLICT,
    VCAT_REVISION_CHANGE,
)
from .index_store import stable_hash
from .messages import cat_bulk_review as BR

FINDING_ISSUE_GROUPING_VERSION = "1.0.0"
SOURCE_DOCUMENT_ROLE_VERSION = "1.0.0"

ROLE_INDIVIDUAL = "individual_drawing"
ROLE_COMPILED = "compiled_or_repeated_candidate"
ROLE_MULTI_PAGE = "multi_page_document"
ROLE_UNIDENTIFIED = "unidentified_document"
ROLE_UNCERTAIN = "uncertain"

ISSUE_CLASS_ENGINEERING = "engineering"
ISSUE_CLASS_DOCUMENTARY = "documentary"
ISSUE_CLASS_MODEL = "model_observation"
ISSUE_CLASS_DOCUMENT_COMPLETENESS = "document_completeness"

_ENGINEERING_CATEGORIES = frozenset(
    {
        VCAT_DIMENSION_CONFLICT,
        VCAT_REVISION_CHANGE,
        CAT_DIMENSION_CHAIN,
        CAT_FOUNDATION_PAD,
        "conflicting_explicit_property",
        "conflicting_technical_note",
    }
)
_DOCUMENTARY_CATEGORIES = frozenset(
    {
        CAT_IDENTITY,
        CAT_MARKER_TARGET,
        CAT_SECTION_DETAIL,
        CAT_UNRESOLVED,
        CAT_DUPLICATE,
        CAT_RELATIONSHIP,
        CAT_NUMBERING,
        CAT_SET,
        CAT_OCR_DOCUMENTARY,
        CAT_OPENING_SCHEDULE,
    }
)
_SEVERITY_RANK = {severity: index for index, severity in enumerate(SEVERITY_LEVELS)}
_REVIEW_STATE_ORDER = {
    "unreviewed": 0,
    "deferred": 1,
    "rejected": 2,
    "resolved": 3,
    "accepted": 4,
}


def _json_object(value: Any) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value or "{}")
        except (TypeError, ValueError):
            return {}
        return parsed if isinstance(parsed, Mapping) else {}
    return {}


def _json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value or "[]")
        except (TypeError, ValueError):
            return []
        return parsed if isinstance(parsed, list) else []
    return []


def _text(value: Any) -> str:
    return str(value or "").strip()


def _issue_class(category: str, finding: Mapping[str, Any], disposition: str = "") -> str:
    origin = _text(finding.get("origin"))
    producer = _text(finding.get("producer"))
    if origin in {"visual_provider", "v2_provider", "provider"} or producer in {
        "v2_provider",
        "visual_provider",
    }:
        return ISSUE_CLASS_MODEL
    if disposition == "document_completeness":
        # CR31: an absent target in a supplied subset is collection/source
        # completeness information, not an engineering or documentary defect.
        return ISSUE_CLASS_DOCUMENT_COMPLETENESS
    if category in _ENGINEERING_CATEGORIES:
        return ISSUE_CLASS_ENGINEERING
    if category in _DOCUMENTARY_CATEGORIES:
        return ISSUE_CLASS_DOCUMENTARY
    # An unknown category is not promoted to engineering. Documentary is the
    # conservative label for an unclassified review item.
    return ISSUE_CLASS_DOCUMENTARY


def _severity(finding: Mapping[str, Any]) -> str:
    value = _text(finding.get("severity"))
    return value if value in _SEVERITY_RANK else SEV_INQUIRY


def _severity_rank(value: str) -> int:
    return _SEVERITY_RANK.get(value, len(_SEVERITY_RANK))


# ---------------------------------------------------------------------------
# Source document roles
# ---------------------------------------------------------------------------


def build_document_roles(db: Any, run_id: str) -> dict[str, Any]:
    """Classify source documents from persisted pages and printed identities.

    A role is *not* an exclusion decision. Every discovered file remains an
    accounted source document and keeps its evidence in the review contract.
    """

    try:
        files = [dict(row) for row in db.get_run_files(run_id)]
    except Exception:
        files = []
    page_rows = [
        dict(row)
        for row in db.conn.execute(
            "SELECT page_uid, run_file_id, page_index, status FROM run_pages "
            "WHERE run_id = ?",
            (run_id,),
        )
    ]
    # EV-9F: a guard-rejected sheet number is not a sheet identity here either.
    from .identity_guard import effective_identity

    identity_rows = [
        dict(effective_identity(row))
        for row in db.conn.execute(
            "SELECT page_uid, normalized_identifier, full_identifier, "
            "identifier_source, evidence_json FROM drawing_identities "
            "WHERE run_id = ?",
            (run_id,),
        )
    ]
    identities_by_page: dict[str, set[str]] = defaultdict(set)
    for row in identity_rows:
        identifier = _text(row.get("normalized_identifier")) or _text(
            row.get("full_identifier")
        )
        if identifier:
            identities_by_page[str(row.get("page_uid") or "")].add(identifier)
    identities_by_file: dict[int, set[str]] = defaultdict(set)
    pages_by_file: dict[int, list[str]] = defaultdict(list)
    for row in page_rows:
        file_id = int(row.get("run_file_id") or 0)
        page_uid = str(row.get("page_uid") or "")
        if page_uid:
            pages_by_file[file_id].append(page_uid)
        identities_by_file[file_id].update(identities_by_page.get(page_uid, ()))
    files_by_identity: dict[str, set[int]] = defaultdict(set)
    for file_id, identities in identities_by_file.items():
        for identifier in identities:
            files_by_identity[identifier].add(file_id)

    out_files: list[dict[str, Any]] = []
    summary: Counter = Counter()
    for row in sorted(files, key=lambda item: str(item.get("rel_path") or "")):
        file_id = int(row.get("run_file_id") or 0)
        rel = _text(row.get("rel_path"))
        pages = pages_by_file.get(file_id, [])
        identities = identities_by_file.get(file_id, set())
        overlapping = sorted(
            identifier
            for identifier in identities
            if len(files_by_identity.get(identifier, ())) > 1
        )
        page_count = int(row.get("page_count") or len(pages) or 0)
        identity_count = len(identities)
        overlap_count = len(overlapping)
        if page_count <= 1 and identity_count == 1:
            role = ROLE_INDIVIDUAL
            confidence = "strong"
            basis = "one page, one printed drawing identity"
        elif page_count > 1 and identity_count >= 2 and overlap_count >= 1:
            role = ROLE_COMPILED
            confidence = "strong" if overlap_count >= 2 else "candidate"
            basis = (
                "multiple pages, multiple printed drawing identities and at least "
                "one identity also present in another source document"
            )
        elif page_count > 1 and identity_count <= 1:
            role = ROLE_MULTI_PAGE
            confidence = "candidate"
            basis = "multiple pages with at most one printed drawing identity"
        elif identity_count == 0:
            role = ROLE_UNIDENTIFIED
            confidence = "unknown"
            basis = "no printed drawing identity was admitted"
        else:
            role = ROLE_UNCERTAIN
            confidence = "unknown"
            basis = "insufficient page/identity evidence for a role"
        summary[role] += 1
        out_files.append(
            {
                "rel_path": rel,
                "page_count": page_count,
                "identity_count": identity_count,
                "identities": sorted(identities),
                "overlapping_identity_count": overlap_count,
                "overlapping_identities": overlapping,
                "role": role,
                "role_confidence": confidence,
                "role_basis": basis,
                "excluded": False,
            }
        )
    compiled = [item for item in out_files if item["role"] == ROLE_COMPILED]
    limitations: list[str] = []
    if compiled:
        limitations.append(
            f"{len(compiled)} upprunaskrá(r) eru líklega samantekt eða endurtekin "
            "framsetning teikninga sem einnig eru til sem einstakar skrár. Þær eru "
            "ekki útilokaðar sjálfkrafa; öll tilvik þeirra eru varðveitt."
        )
    return {
        "version": SOURCE_DOCUMENT_ROLE_VERSION,
        "status": "classified_from_persisted_evidence",
        "files": out_files,
        "summary": {
            "total_files": len(out_files),
            "individual_drawing": summary.get(ROLE_INDIVIDUAL, 0),
            "compiled_or_repeated_candidate": summary.get(ROLE_COMPILED, 0),
            "multi_page_document": summary.get(ROLE_MULTI_PAGE, 0),
            "unidentified_document": summary.get(ROLE_UNIDENTIFIED, 0),
            "uncertain": summary.get(ROLE_UNCERTAIN, 0),
            "excluded_files": 0,
        },
        "limitations": limitations,
        "note_is": (
            "Hlutverk skráa er lesið úr síðum og prentuðum auðkennum sem þegar "
            "eru vistuð. Það er flokkunarábending, ekki sjálfvirk útilokun, og "
            "skráarheiti er aldrei eitt sér grundvöllur flokkunar."
        ),
    }


# ---------------------------------------------------------------------------
# Finding issue identity
# ---------------------------------------------------------------------------


def _finding_drawings(
    db: Any, run_id: str
) -> dict[int, list[dict[str, Any]]]:
    rows = db.conn.execute(
        "SELECT fd.finding_id, fd.relation, fd.ordinal, fd.page_uid, "
        "fd.drawing_identifier, fd.rel_path "
        "FROM finding_drawings fd JOIN findings f ON f.finding_id = fd.finding_id "
        "WHERE f.run_id = ? ORDER BY fd.finding_id, fd.relation, fd.ordinal",
        (run_id,),
    )
    out: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        out[int(row["finding_id"])].append(dict(row))
    return out


def _native_projects_by_page(
    db: Any, run_id: str
) -> dict[str, str]:
    rows = db.conn.execute(
        "SELECT page_uid, field_value, method FROM titleblock_fields "
        "WHERE run_id = ? AND field_key = 'project_number'",
        (run_id,),
    )
    values: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        method = _text(row["method"]).casefold()
        if "ocr" in method or "fused" in method or "filename" in method:
            continue
        value = _text(row["field_value"])
        if value:
            values[str(row["page_uid"])].add(value)
    return {
        page: next(iter(items)) for page, items in values.items() if len(items) == 1
    }


def _evidence_drawings(finding: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Fallback drawing identity from the contract evidence for visual findings."""

    out: list[dict[str, Any]] = []
    evidence = _json_object(finding.get("evidence"))
    for side_name in ("source", "target"):
        side = _json_object(evidence.get(side_name))
        pdf = _json_object(side.get("pdf"))
        rel = _text(pdf.get("rel_path") or side.get("rel_path"))
        identifier = _text(side.get("drawing_identifier"))
        page = _text(side.get("page_uid"))
        if rel or identifier or page:
            out.append(
                {
                    "relation": side_name,
                    "page_uid": page,
                    "drawing_identifier": identifier,
                    "rel_path": rel,
                }
            )
    for key, relation in (("source_locations", "source"), ("target_locations", "target")):
        for item in evidence.get(key) or ():
            location = _json_object(_json_object(item).get("location") or item)
            rel = _text(location.get("pdf_rel_path") or location.get("rel_path"))
            identifier = _text(location.get("drawing_identifier"))
            page = _text(location.get("page_uid"))
            if rel or identifier or page:
                out.append(
                    {
                        "relation": relation,
                        "page_uid": page,
                        "drawing_identifier": identifier,
                        "rel_path": rel,
                    }
                )
    return out


def _finding_project_scope(
    finding: Mapping[str, Any],
    drawings: Sequence[Mapping[str, Any]],
    project_by_page: Mapping[str, str],
) -> tuple[str, dict[str, Any]]:
    projects: set[str] = set()
    source_documents: set[str] = set()
    for drawing in drawings:
        page = _text(drawing.get("page_uid"))
        project = project_by_page.get(page)
        if project:
            projects.add(project)
        rel = _text(drawing.get("rel_path"))
        if rel and _text(drawing.get("relation")) == "source":
            source_documents.add(rel)
    if len(projects) == 1:
        return f"project:{next(iter(projects))}", {
            "kind": "project",
            "project_numbers": sorted(projects),
            "source_documents": sorted(source_documents),
        }
    if len(projects) > 1:
        return "mixed:" + ";".join(sorted(projects)), {
            "kind": "mixed_project_scope",
            "project_numbers": sorted(projects),
            "source_documents": sorted(source_documents),
        }
    # Without a native project number, never merge two different source
    # documents into one issue. A single source document is a safe scope.
    if len(source_documents) == 1:
        return f"source:{next(iter(source_documents))}", {
            "kind": "source_document",
            "project_numbers": [],
            "source_documents": sorted(source_documents),
        }
    if source_documents:
        return "source-set:" + "|".join(sorted(source_documents)), {
            "kind": "source_document_set",
            "project_numbers": [],
            "source_documents": sorted(source_documents),
        }
    return f"unverified:{finding.get('kind')}:{finding.get('finding_id')}", {
        "kind": "unverified",
        "project_numbers": [],
        "source_documents": [],
    }


def _structured_subject(
    rule_id: str, category: str, comparison: Mapping[str, Any], raw: Mapping[str, Any]
) -> tuple[tuple[Any, ...], str, dict[str, Any]]:
    """Return (identity tuple, method, display subject) without message text."""

    if rule_id == "R-E2":
        identifier = _text(comparison.get("identifier"))
        targets = tuple(
            sorted(_text(value) for value in _json_list(comparison.get("exact_targets")) if _text(value))
        )
        if identifier and targets:
            return (
                ("ambiguous_reference", identifier, targets),
                "ambiguous_reference_identifier_and_exact_target_set",
                {
                    "kind": "ambiguous_reference",
                    "identifier": identifier,
                    "exact_targets": list(targets),
                    "exact_target_count": len(targets),
                },
            )
    if rule_id == "R-D1" and comparison.get("disposition") == "document_completeness":
        # CR31: all absent targets in one rule/series group are one
        # document-completeness issue, not one actionable issue per identifier.
        group_key = _text(raw.get("group_key"))
        if group_key:
            return (
                ("document_completeness", group_key),
                "document_completeness_group",
                {
                    "kind": "document_completeness",
                    "group_key": group_key,
                },
            )
    if rule_id == "R-E1":
        if comparison.get("duplicate_submission_context"):
            hashes = tuple(
                sorted(
                    _text(value)
                    for value in _json_list(comparison.get("source_hashes"))
                    if _text(value)
                )
            )
            if hashes:
                return (
                    ("duplicate_submission_context", hashes),
                    "duplicate_submission_source_document_set",
                    {
                        "kind": "duplicate_submission_context",
                        "source_hashes": list(hashes),
                        "source_document_count": len(hashes),
                    },
                )
        identifier = _text(comparison.get("normalized_identifier"))
        pages = tuple(
            sorted(_text(value) for value in _json_list(comparison.get("pages")) if _text(value))
        )
        if identifier and pages:
            return (
                ("duplicate_identifier", identifier, pages),
                "duplicate_identifier_and_page_set",
                {
                    "kind": "duplicate_identifier",
                    "identifier": identifier,
                    "pages": list(pages),
                    "page_count": len(pages),
                },
            )
    if rule_id == "R-J2":
        mark = _text(comparison.get("mark"))
        project = _text(comparison.get("project_number"))
        if mark and project:
            return (
                ("foundation_type", project, mark),
                "foundation_type_project_and_mark",
                {
                    "kind": "foundation_type",
                    "mark": mark,
                    "project_number": project,
                },
            )
    group_key = _text(raw.get("group_key"))
    if group_key:
        source = _text(raw.get("source_identifier"))
        targets = tuple(
            sorted(
                _text(value)
                for value in _json_list(raw.get("target_identifiers_json"))
                if _text(value)
            )
        )
        return (
            ("stored_group", group_key, source, targets),
            "stored_rule_group_key",
            {
                "kind": "rule_group",
                "group_key": group_key,
                "source_identifier": source or None,
                "target_identifiers": list(targets),
            },
        )
    return (
        ("singleton", _text(raw.get("kind") or "phase3_finding"), raw.get("finding_id")),
        "singleton_no_structured_subject",
        {"kind": "singleton"},
    )


@dataclass
class _MutableGroup:
    issue_key: str
    rule_id: str
    category: str
    issue_class: str
    grouping_method: str
    scope: dict[str, Any]
    subject: dict[str, Any]
    title_is: str
    summary_is: str
    severity: str = SEV_INQUIRY
    severity_counts: Counter = field(default_factory=Counter)
    review_status_counts: Counter = field(default_factory=Counter)
    current_count: int = 0
    stale_count: int = 0
    member_ids: list[int] = field(default_factory=list)
    member_keys: list[str] = field(default_factory=list)
    member_kinds: Counter = field(default_factory=Counter)
    members_preview: list[dict[str, Any]] = field(default_factory=list)
    drawings: dict[tuple[str, str, str], dict[str, Any]] = field(default_factory=dict)
    source_documents: set[str] = field(default_factory=set)

    def add(self, finding: Mapping[str, Any], raw: Mapping[str, Any], drawings: Sequence[Mapping[str, Any]], preview_limit: int = 20) -> None:
        severity = _severity(finding)
        self.severity_counts[severity] += 1
        if _severity_rank(severity) < _severity_rank(self.severity):
            self.severity = severity
        status = _text(finding.get("review_status")) or "unreviewed"
        self.review_status_counts[status] += 1
        if finding.get("machine_stale"):
            self.stale_count += 1
        else:
            self.current_count += 1
        kind = _text(finding.get("kind")) or "phase3_finding"
        self.member_kinds[kind] += 1
        self.member_ids.append(int(finding.get("finding_id") or 0))
        self.member_keys.append(f"{kind}:{int(finding.get('finding_id') or 0)}")
        if len(self.members_preview) < preview_limit:
            self.members_preview.append(
                {
                    "finding_id": int(finding.get("finding_id") or 0),
                    "kind": kind,
                    "review_status": status,
                    "machine_stale": bool(finding.get("machine_stale")),
                    "severity": severity,
                    "source_document": next(
                        (
                            _text(item.get("rel_path"))
                            for item in drawings
                            if _text(item.get("relation")) == "source"
                        ),
                        None,
                    ),
                    "summary_is": _text(finding.get("summary_is")),
                }
            )
        for drawing in drawings:
            key = (
                _text(drawing.get("relation")),
                _text(drawing.get("drawing_identifier")),
                _text(drawing.get("rel_path")),
            )
            entry = self.drawings.setdefault(
                key,
                {
                    "relation": key[0],
                    "drawing_identifier": key[1] or None,
                    "rel_path": key[2] or None,
                    "page_uids": [],
                },
            )
            page = _text(drawing.get("page_uid"))
            if page and page not in entry["page_uids"]:
                entry["page_uids"].append(page)
            rel = _text(drawing.get("rel_path"))
            if rel and key[0] == "source":
                self.source_documents.add(rel)

    @property
    def review_state(self) -> str:
        if len(self.review_status_counts) == 1:
            return next(iter(self.review_status_counts))
        return "mixed"

    @property
    def pending_count(self) -> int:
        return int(self.review_status_counts.get("unreviewed", 0)) + int(
            self.review_status_counts.get("deferred", 0)
        )


def _group_sort_key(group: _MutableGroup) -> tuple[Any, ...]:
    return (
        _severity_rank(group.severity),
        0 if group.issue_class == ISSUE_CLASS_ENGINEERING else 1,
        _REVIEW_STATE_ORDER.get(group.review_state, 9),
        -len(group.member_ids),
        group.title_is,
        group.issue_key,
    )


def _plural_msg(value: Any, one, other):
    try:
        return one() if int(value) == 1 else other()
    except (TypeError, ValueError):
        return other()


def _subject_text(subject: Mapping[str, Any]) -> str:
    kind = _text(subject.get("kind"))
    if kind == "ambiguous_reference":
        count = subject.get("exact_target_count")
        return BR.BR_SUBJECT_AMBIGUOUS(
            identifier=subject.get("identifier"),
            count=count,
            target=_plural_msg(
                count, BR.BR_SUBJECT_EXACT_ONE, BR.BR_SUBJECT_EXACT_OTHER
            ),
        ).icelandic()
    if kind == "duplicate_identifier":
        count = subject.get("page_count")
        return BR.BR_SUBJECT_DUPLICATE(
            identifier=subject.get("identifier"),
            count=count,
            sheet=_plural_msg(count, BR.BR_SHEET_ONE, BR.BR_SHEET_OTHER),
        ).icelandic()
    if kind == "duplicate_submission_context":
        count = subject.get("source_document_count")
        return BR.BR_SUBJECT_DUPLICATE_SUBMISSION(
            count=count,
            source=_plural_msg(
                count, BR.BR_SUBJECT_SOURCE_ONE, BR.BR_SUBJECT_SOURCE_OTHER
            ),
        ).icelandic()
    if kind == "document_completeness":
        return BR.BR_SUBJECT_DOCUMENT_COMPLETENESS().icelandic()
    if kind == "foundation_type":
        return BR.BR_SUBJECT_FOUNDATION(
            mark=subject.get("mark"),
            project=subject.get("project_number"),
        ).icelandic()
    if kind == "rule_group":
        return BR.BR_SUBJECT_RULE_GROUP(
            key=str(subject.get("group_key") or "")[:10]
        ).icelandic()
    return BR.BR_SUBJECT_SINGLETON().icelandic()


def build_issue_groups(
    db: Any,
    run_id: str,
    findings: Sequence[dict[str, Any]],
    document_roles: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the distinct-issue projection and annotate each finding.

    Every input finding remains in the contract. The function only adds an
    ``issue_key`` (and a few display fields) to the finding dicts and returns a
    read-only group projection. It never writes the database.
    """

    raw_rows = {
        int(row["finding_id"]): dict(row)
        for row in db.conn.execute(
            "SELECT finding_id, rule_id, category, severity, review_status, "
            "group_key, comparison_json, source_identifier, "
            "target_identifiers_json, title_is, summary_is FROM findings "
            "WHERE run_id = ?",
            (run_id,),
        )
    }
    drawings_by_finding = _finding_drawings(db, run_id)
    project_by_page = _native_projects_by_page(db, run_id)
    role_by_rel = {
        _text(item.get("rel_path")): item
        for item in (document_roles or {}).get("files", [])
        if isinstance(item, Mapping)
    }
    groups: dict[str, _MutableGroup] = {}
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        kind = _text(finding.get("kind")) or "phase3_finding"
        finding_id = int(finding.get("finding_id") or 0)
        raw = raw_rows.get(finding_id) if kind == "phase3_finding" else None
        if raw is None:
            # A visual or otherwise projected finding: keep it as one distinct
            # item unless a future structured subject is explicitly available.
            raw = {
                "kind": kind,
                "finding_id": finding_id,
                "rule_id": _text(finding.get("rule_id") or finding.get("producer")),
                "category": _text(finding.get("category")),
                "group_key": None,
                "source_identifier": None,
                "target_identifiers_json": None,
            }
            comparison = {}
        else:
            comparison = _json_object(raw.get("comparison_json"))
        rule_id = _text(raw.get("rule_id") or finding.get("rule_id") or finding.get("producer"))
        category = _text(raw.get("category") or finding.get("category"))
        subject_key, method, subject = _structured_subject(
            rule_id, category, comparison, raw
        )
        drawings = drawings_by_finding.get(finding_id, [])
        if not drawings:
            drawings = _evidence_drawings(finding)
        scope_key, scope = _finding_project_scope(
            finding, drawings, project_by_page
        )
        if scope.get("kind") == "mixed_project_scope":
            # A single finding whose own linked pages span projects is a genuine
            # cross-project observation. It is shown as its own mixed-scope issue
            # and is never merged with a pure-project group or another finding.
            issue_key = stable_hash(
                "issue",
                FINDING_ISSUE_GROUPING_VERSION,
                "mixed_project_scope",
                rule_id,
                category,
                scope_key,
                finding_id,
            )
            scope["mixed_project_scope"] = True
            scope["note_is"] = (
                "Tengd blöð þessa atriðis bera fleiri en eitt prentað "
                "verkefnisnúmer; atriðinu er haldið aðskildu og það er ekki "
                "sameinað verkefnishópum."
            )
        else:
            issue_key = stable_hash(
                "issue",
                FINDING_ISSUE_GROUPING_VERSION,
                rule_id,
                category,
                scope_key,
                subject_key,
            )
        finding["issue_key"] = issue_key
        finding["issue_class"] = _issue_class(
            category, finding, _text(comparison.get("disposition"))
        )
        finding["issue_subject"] = subject
        group = groups.get(issue_key)
        if group is None:
            group = _MutableGroup(
                issue_key=issue_key,
                rule_id=rule_id,
                category=category,
                issue_class=finding["issue_class"],
                grouping_method=method,
                scope=scope,
                subject=subject,
                title_is=_text(finding.get("title_is"))
                or BR.BR_GROUP_FALLBACK_TITLE().icelandic(),
                summary_is=_text(finding.get("summary_is")),
            )
            groups[issue_key] = group
        group.add(finding, raw, drawings)
        # A group display summary is the first member's summary. It is never
        # used as identity, and no two groups are merged because summaries match.
        if not group.summary_is and _text(finding.get("summary_is")):
            group.summary_is = _text(finding.get("summary_is"))

    out_groups: list[dict[str, Any]] = []
    for group in sorted(groups.values(), key=_group_sort_key):
        drawings = sorted(
            group.drawings.values(),
            key=lambda item: (
                item.get("relation") or "",
                item.get("drawing_identifier") or "",
                item.get("rel_path") or "",
            ),
        )
        all_drawing_ids = sorted(
            {
                _text(item.get("drawing_identifier"))
                for item in drawings
                if _text(item.get("drawing_identifier"))
            }
        )
        source_drawing_ids = sorted(
            {
                _text(item.get("drawing_identifier"))
                for item in drawings
                if item.get("relation") == "source"
                and _text(item.get("drawing_identifier"))
            }
        )
        target_drawing_ids = sorted(
            {
                _text(item.get("drawing_identifier"))
                for item in drawings
                if item.get("relation") == "target"
                and _text(item.get("drawing_identifier"))
            }
        )
        # The subject drawing(s) are the drawings the issue is *about*. A
        # reference ambiguity is about its exact targets; a duplicate identity is
        # about the pages that carry the identity; a type check is about both the
        # type drawing and the occurrence drawing.
        if group.rule_id == "R-E2":
            subject_drawing_ids = target_drawing_ids or all_drawing_ids
        elif group.rule_id == "R-E1":
            subject_drawing_ids = source_drawing_ids or all_drawing_ids
        elif group.rule_id == "R-J2":
            subject_drawing_ids = sorted(
                set(source_drawing_ids) | set(target_drawing_ids)
            ) or all_drawing_ids
        else:
            subject_drawing_ids = all_drawing_ids
        rel_paths = sorted(
            {
                _text(item.get("rel_path"))
                for item in drawings
                if _text(item.get("rel_path"))
            }
        )
        source_pages = {
            page
            for item in drawings
            if item.get("relation") == "source"
            for page in item.get("page_uids") or ()
        }
        target_pages = {
            page
            for item in drawings
            if item.get("relation") == "target"
            for page in item.get("page_uids") or ()
        }
        page_count = len(source_pages | target_pages)
        document_roles_for_group = [
            {
                "rel_path": rel,
                "role": _text(role_by_rel.get(rel, {}).get("role")),
                "role_confidence": _text(
                    role_by_rel.get(rel, {}).get("role_confidence")
                ),
            }
            for rel in rel_paths
        ]
        repeated = any(
            item["role"] == ROLE_COMPILED for item in document_roles_for_group
        )
        summary_is = group.summary_is
        subject = group.subject
        if subject.get("kind") == "ambiguous_reference":
            count = subject.get("exact_target_count")
            summary_is = BR.BR_AMBIGUOUS(
                identifier=subject.get("identifier"),
                count=count,
                target=_plural_msg(
                    count, BR.BR_TARGET_SHEET_ONE, BR.BR_TARGET_SHEET_OTHER
                ),
                members=len(group.member_ids),
            ).icelandic()
        elif subject.get("kind") == "duplicate_identifier":
            count = subject.get("page_count")
            summary_is = BR.BR_DUPLICATE(
                identifier=subject.get("identifier"),
                count=count,
                sheet=_plural_msg(count, BR.BR_SHEET_ONE, BR.BR_SHEET_OTHER),
                members=len(group.member_ids),
            ).icelandic()
        elif subject.get("kind") == "duplicate_submission_context":
            summary_is = BR.BR_DUPLICATE_SUBMISSION(
                members=len(group.member_ids),
                documents=subject.get("source_document_count"),
            ).icelandic()
        elif subject.get("kind") == "document_completeness":
            summary_is = BR.BR_DOCUMENT_COMPLETENESS(
                members=len(group.member_ids),
            ).icelandic()
        out_groups.append(
            {
                "issue_key": group.issue_key,
                "grouping_version": FINDING_ISSUE_GROUPING_VERSION,
                "grouping_method": group.grouping_method,
                "rule_id": group.rule_id,
                "category": group.category,
                "issue_class": group.issue_class,
                "title_is": group.title_is,
                "summary_is": summary_is,
                "subject": group.subject,
                "subject_is": _subject_text(group.subject),
                "severity": group.severity,
                "severity_counts": dict(sorted(group.severity_counts.items())),
                "occurrence_count": len(group.member_ids),
                "current_count": group.current_count,
                "stale_count": group.stale_count,
                "review_status_counts": dict(
                    sorted(group.review_status_counts.items())
                ),
                "review_state": group.review_state,
                "pending_count": group.pending_count,
                "member_finding_ids": group.member_ids,
                "member_keys": group.member_keys,
                "member_kinds": dict(sorted(group.member_kinds.items())),
                "members_preview": group.members_preview,
                "members_total": len(group.member_ids),
                "members_preview_truncated": len(group.member_ids)
                > len(group.members_preview),
                "scope": group.scope,
                "affected_drawings": subject_drawing_ids,
                "affected_drawing_count": len(subject_drawing_ids),
                "all_drawing_identifiers": all_drawing_ids,
                "source_drawing_identifiers": source_drawing_ids,
                "target_drawing_identifiers": target_drawing_ids,
                "affected_source_documents": rel_paths,
                "affected_page_count": page_count,
                "source_page_count": len(source_pages),
                "target_page_count": len(target_pages),
                "source_document_roles": document_roles_for_group,
                "package_context": (
                    "repeated_or_compiled_source_representation"
                    if repeated
                    else "individual_or_unresolved_source_documents"
                ),
                "package_context_is": (
                    "Að minnsta kosti ein upprunaskrá er líklega samantekt eða "
                    "endurtekin framsetning; tilvik hennar eru varðveitt en ekki "
                    "sjálfstæðar hönnunarvillur."
                    if repeated
                    else "Engin skrá í hópnum er flokkuð sem samantekt/endurtekning "
                    "á grundvelli vistuðu síðu- og auðkennagagna."
                ),
                "authority": (
                    "presentation_grouping_only_no_finding_mutation"
                ),
                "evidence_occurrences_preserved": True,
            }
        )

    # Related issues share a structured subject (for example R-E1 and R-E2 for
    # the same identifier) but are never merged. The link is informational.
    subject_to_keys: dict[str, list[str]] = defaultdict(list)
    for group in out_groups:
        subject = group["subject"]
        if subject.get("kind") in {"ambiguous_reference", "duplicate_identifier"}:
            key = f"{subject.get('identifier')}"
            subject_to_keys[key].append(group["issue_key"])
    by_key = {group["issue_key"]: group for group in out_groups}
    for group in out_groups:
        subject = group["subject"]
        if subject.get("kind") not in {"ambiguous_reference", "duplicate_identifier"}:
            group["related_issue_keys"] = []
            continue
        key = f"{subject.get('identifier')}"
        related = [
            other
            for other in subject_to_keys.get(key, [])
            if other != group["issue_key"]
        ]
        group["related_issue_keys"] = related
        group["related_issues"] = [
            {
                "issue_key": other,
                "rule_id": by_key[other]["rule_id"],
                "category": by_key[other]["category"],
                "occurrence_count": by_key[other]["occurrence_count"],
            }
            for other in related
        ]

    by_class = Counter(group["issue_class"] for group in out_groups)
    by_review = Counter(group["review_state"] for group in out_groups)
    return {
        "version": FINDING_ISSUE_GROUPING_VERSION,
        "method": (
            "deterministic_rule_subject+project_or_source_scope; "
            "no message-text identity; singleton when no structured subject"
        ),
        "groups": out_groups,
        "summary": {
            "distinct_issues": len(out_groups),
            "occurrences": sum(group["occurrence_count"] for group in out_groups),
            "by_issue_class": dict(sorted(by_class.items())),
            "by_review_state": dict(sorted(by_review.items())),
            "current_occurrences": sum(group["current_count"] for group in out_groups),
            "stale_occurrences": sum(group["stale_count"] for group in out_groups),
            "pending_occurrences": sum(group["pending_count"] for group in out_groups),
            "document_roles": dict((document_roles or {}).get("summary") or {}),
        },
    }


__all__ = [
    "FINDING_ISSUE_GROUPING_VERSION",
    "SOURCE_DOCUMENT_ROLE_VERSION",
    "ISSUE_CLASS_DOCUMENTARY",
    "ISSUE_CLASS_DOCUMENT_COMPLETENESS",
    "ISSUE_CLASS_ENGINEERING",
    "ISSUE_CLASS_MODEL",
    "ROLE_COMPILED",
    "ROLE_INDIVIDUAL",
    "ROLE_MULTI_PAGE",
    "ROLE_UNCERTAIN",
    "ROLE_UNIDENTIFIED",
    "build_document_roles",
    "build_issue_groups",
]
