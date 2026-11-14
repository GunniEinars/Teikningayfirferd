"""Read-only deterministic cross-page grid-system correspondence (CORE-Q12).

CORE-Q10 classified one page's printed grid axes against that page's own native
grid lines. CORE-Q11 showed that a page-scoped classification is not enough to
admit a cross-page relationship: two pages can print the same axis labels and
the same millimetre values without belonging to one physical grid system.

This module answers one narrow question, without writing anything:

    Do two pages' independently classified grid spans provide enough
    *independent* evidence that their grid axes belong to the same physical
    grid system?

It reuses, rather than duplicates, the existing deterministic owners:

* :func:`bim_engine.grid_axes.classify_page_grid_axes` for the page-scoped
  classification (native grid lines, axis identity, scale and refusal rules);
* :func:`bim_engine.v2_element_binding.canonical_axis_label` for axis identity;
* the persisted ``drawing_identities`` / ``titleblock_fields`` for drawing
  identity and its native/OCR field authority;
* the persisted ``visual_comparisons.deterministic_json.relationship`` payload
  and the reconciled cross-drawing edges for existing page relationships;
* ``run_files.sha256`` and the page-uid derivation for current-source identity.

The projection is not a comparison, finding, subject identity or review
decision. Every result carries :data:`GRID_CORRESPONDENCE_AUTHORITY`.

Deterministic correspondence rule (summary)
-------------------------------------------
A pair is confirmed only when all of the following hold:

1. both pages have at least one independently confirmed native grid span in the
   same display orientation, border and axis family;
2. the shared canonical axis labels form one contiguous interval of at least
   three labels (therefore at least two independent spans);
3. every shared consecutive span is ``grid_axis_span_confirmed`` as a primary
   observation on both pages, with agreeing printed values and the same declared
   scale;
4. the scale-normalised millimetre spacings agree within the CORE-Q10
   ``GRID_SPAN_VALUE_TOLERANCE`` (0.1 %);
5. the stored coordinate progression has the same direction on both pages (a
   reversed/mirrored view is not silently accepted);
6. neither page carries a page-wide unresolved axis identity, an unresolved
   same-pair reading, a duplicate/competing axis identity, or more than one
   confirmed axis family on the same border;
7. both drawing identities are current, unambiguous and native, and the
   relationship's project and discipline agree with them; and
8. an existing, independent page relationship (the reconciled
   ``shared_section_reference_context`` that already joins two quadrants of one
   plan) corroborates the pairing.

A matching measurement alone is never enough. If the grid evidence is consistent
but the independent relationship, identity authority, scale cohort or coordinate
frame is missing, the pair is ``CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW``. A
contradiction is ``AMBIGUOUS_OR_COMPETING_GRID_SYSTEM`` or ``UNSUPPORTED``.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from .constants import (
    EDGE_DRAWING_MENTIONS,
    EDGE_DRAWING_REFERENCES,
    IDENT_AGREE,
    IDENT_TITLEBLOCK_ONLY,
    INDEX_RULE_VERSION,
    PAGE_EXTRACTED,
    SCHEMA_VERSION,
)
from .correspondence_contract import (
    CORRESPONDENCE_CONTRACT_VERSION,
    build_correspondence_contract,
)
from .cross_drawing import build_cross_drawing_graph
from .dimension_annotations import DIMENSION_ANNOTATION_VERSION
from .grid_axes import (
    AXIS_LABEL_LINE_TOL_PT,
    GRID_AXIS_CLASSIFICATION_VERSION,
    GRID_SPAN_VALUE_TOLERANCE,
    STATUS_AMBIGUOUS_AXIS_IDENTITY,
    STATUS_AMBIGUOUS_GEOMETRY,
    STATUS_GRID_AXIS_SPAN_CONFIRMED,
    STATUS_INSUFFICIENT_SCALE,
    STATUS_INSUFFICIENT_SCOPE,
    AxisObservation,
    GridAnnotation,
    PageClassification,
    _family_key,
    classify_page_grid_axes,
)
from .identity import page_uid as make_page_uid
from .identity_guard import effective_identity
from .native_dimension_comparison import (
    _PLACEHOLDER_COMPACT,
    _compact_token,
    _project_evidence,
)
from .profiles import norm_identifier
from .spatial_geometry import SPATIAL_GEOMETRY_VERSION
from .v2_element_binding import (
    AXIS_LABEL_SHAPE_DIGIT,
    AXIS_LABEL_SHAPE_LETTER,
    AXIS_LABEL_SHAPE_LETTER_DIGITS,
    AxisLabel,
)

#: Version of the correspondence rule set. A behavioural change is a new
#: version recorded in every projection.
#:
#: 1.1.0 (CORE-Q12R) tightened the native-authority and project-value gates and
#: made the per-system support record distinguish independent evidence from
#: consistency preconditions. The confirmed/candidate/refused classes themselves
#: are unchanged.
#: 1.2.0 (CORE-Q12R2) requires a genuine non-empty shared-target set for a
#: shared-section relationship, rejects placeholder/empty discipline and printed
#: identifiers, and records deterministic project/discipline/drawing-identity
#: equality witnesses so the retained package can be audited for equality.
GRID_CORRESPONDENCE_VERSION = "1.2.0"

#: Deterministic, privacy-preserving equality witness contract. A witness is a
#: one-way digest of one canonicalised value under a versioned domain. Equal
#: witnesses demonstrate that the producer supplied the same canonical value on
#: the two sides; they do not, by themselves, prove that the canonical value is
#: the same as an independent source reading.
EQUALITY_WITNESS_VERSION = "1.0.0"
EQUALITY_WITNESS_NORMALIZATION = (
    "project:norm_identifier_v1|discipline:uppercase_whitespace_v1|"
    "drawing_identity:norm_identifier_v1"
)

#: Explicit non-admitting authority carried by every result.
GRID_CORRESPONDENCE_AUTHORITY = "read_only_correspondence_not_admitted"

#: The projection establishes cross-page identity only from the documented
#: evidence; it never claims a global building grid.
CROSS_PAGE_IDENTITY_SUPPORTED = "established_by_supported_evidence_only"

#: A confirmed correspondence needs at least three shared canonical axis labels
#: (two independent spans). A single matching span is not proof.
MIN_CORRESPONDENCE_SHARED_AXES = 3
MIN_CORRESPONDENCE_SHARED_SPANS = 2

#: Cross-page spacing agreement. This is the same 0.1 % value CORE-Q10 uses to
#: distinguish a grid span from an inset on one page; it is not a new, looser
#: tolerance. It is applied to scale-normalised spacings, so a 1:100 page can be
#: compared with a 1:50 page without weakening the per-page rule.
GRID_CORRESPONDENCE_SPACING_TOLERANCE = GRID_SPAN_VALUE_TOLERANCE

#: The existing deterministic comparator's default numeric tolerance for a
#: length property (``bim_engine.visual_comparison``). A value-independent grid
#: correspondence records a printed-value difference at this tolerance so the
#: correspondence evidence and the resulting comparison agree. It is not used by
#: the accepted CORE-Q12 value-agreement gate, which keeps its own 0.1 % rule.
GRID_VALUE_COMPARISON_TOLERANCE_MM = 0.5

#: Minimum distinct native line separation for two neighbouring axes. This is
#: the existing CORE-Q10 ``AXIS_LABEL_LINE_TOL_PT`` (6 pt); a smaller separation
#: is not two distinguishable axes.
MIN_AXIS_SEPARATION_PT = AXIS_LABEL_LINE_TOL_PT

# --- correspondence classifications -----------------------------------------

CORRESPONDENCE_CONFIRMED = "CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE"
#: CONSTRUCTION REVIEW-2: a correspondence whose identity comes from independent
#: structure (shared canonical axes, native grid lines, declared scale,
#: coordinate progression, native identity and an existing shared-section
#: relationship) and deliberately *not* from agreement of the printed span
#: values. The printed values are compared afterwards by the existing comparator.
CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT = (
    "CORRESPONDENCE_CONFIRMED_BY_VALUE_INDEPENDENT_STRUCTURE"
)
CORRESPONDENCE_CANDIDATE = "CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW"
AMBIGUOUS_OR_COMPETING = "AMBIGUOUS_OR_COMPETING_GRID_SYSTEM"
INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
UNSUPPORTED = "UNSUPPORTED"

CLASSIFICATIONS = (
    CORRESPONDENCE_CONFIRMED,
    CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT,
    CORRESPONDENCE_CANDIDATE,
    AMBIGUOUS_OR_COMPETING,
    INSUFFICIENT_EVIDENCE,
    UNSUPPORTED,
)

#: Correspondence modes. ``value_agreement`` is the accepted CORE-Q12 rule and
#: remains the default. ``value_independent`` applies the CONSTRUCTION REVIEW-2
#: structural rule and is additive: it never changes the accepted CORE-Q12
#: result when the caller asks for the default mode.
CORRESPONDENCE_MODE_VALUE_AGREEMENT = "value_agreement"
CORRESPONDENCE_MODE_VALUE_INDEPENDENT = "value_independent"
CORRESPONDENCE_MODES = (
    CORRESPONDENCE_MODE_VALUE_AGREEMENT,
    CORRESPONDENCE_MODE_VALUE_INDEPENDENT,
)

#: Behavioural version of the value-independent structural rule.
VALUE_INDEPENDENT_GRID_CORRESPONDENCE_VERSION = "1.0.0"

#: The confirmed classifications consumed by the comparison adapter.
CONFIRMED_CLASSIFICATIONS = frozenset(
    {CORRESPONDENCE_CONFIRMED, CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT}
)


def is_confirmed_classification(value: Any) -> bool:
    """Whether a classification is one of the confirmed correspondence tiers."""

    return str(value or "") in CONFIRMED_CLASSIFICATIONS

# --- relationship bases ------------------------------------------------------

RELATIONSHIP_SHARED_SECTION = "shared_section_reference_context"
RELATIONSHIP_EXISTING_COMPARISON = "existing_comparison"
RELATIONSHIP_DRAWING_REFERENCE = "resolved_drawing_reference"
RELATIONSHIP_DRAWING_MENTION = "resolved_drawing_mention"

_CONFIRMING_RELATIONSHIP_BASES = frozenset({RELATIONSHIP_SHARED_SECTION})

_UNRESOLVED_STATUSES = frozenset(
    {
        STATUS_AMBIGUOUS_AXIS_IDENTITY,
        STATUS_AMBIGUOUS_GEOMETRY,
        STATUS_INSUFFICIENT_SCALE,
        # CORE-Q12R: an axis label with no native grid line leaves the grid
        # system scope unresolved. It cannot be proven unrelated to the shared
        # system, so it is treated exactly like the other unresolved states.
        STATUS_INSUFFICIENT_SCOPE,
    }
)

#: Fields whose own evidence authority must be native before they may be used
#: to establish a correspondence. ``project`` is the presentation name and is
#: deliberately not used as authority for the compared project *number*.
_REQUIRED_NATIVE_FIELDS = ("project_number", "discipline", "drawing_number")

#: Identity agreements that prove a printed/title-block identity. A
#: filename-only identity is never a printed drawing identity.
_PRINTED_IDENTITY_AGREEMENTS = frozenset({IDENT_AGREE, IDENT_TITLEBLOCK_ONLY})

#: Explicitly non-native field authorities. These are refused as insufficient
#: evidence rather than downgraded, because the value itself came partly or
#: wholly from OCR.
_NON_NATIVE_FIELD_ORIGINS = frozenset({"ocr", "fused"})



def _norm(value: Any) -> str:
    return " ".join(str(value or "").strip().split()).upper()


def _norm_project(value: Any) -> str | None:
    """Canonical project-number form using the production project rule.

    Returns ``None`` for an empty, placeholder or unparseable value. This is the
    same rule the native comparison uses for cross-revision project evidence, so
    a project number with incidental spacing/punctuation cannot be falsely
    refused and a project *name* cannot be used as project authority.
    """
    normalized, _problem = _project_evidence(value)
    return normalized


def _round(value: float | None, digits: int = 6) -> float | None:
    return round(float(value), digits) if value is not None else None


def _relative_difference(left: float, right: float) -> float:
    return abs(float(left) - float(right)) / max(abs(float(left)), abs(float(right)), 1.0)


def _equality_witness(kind: str, normalized: str | None) -> str | None:
    """Deterministic one-way witness for one canonicalised value."""
    if not normalized:
        return None
    payload = (
        f"q12-equality-witness\x00{EQUALITY_WITNESS_VERSION}\x00{kind}\x00{normalized}"
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _set_witness(kind: str, values: Iterable[str]) -> str | None:
    """Deterministic one-way witness for a sorted, de-duplicated set."""
    items = sorted({str(value) for value in values if str(value).strip()})
    if not items:
        return None
    payload = (
        f"q12-set-witness\x00{EQUALITY_WITNESS_VERSION}\x00{kind}\x00"
        + "\x00".join(items)
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _discipline_evidence(value: Any) -> tuple[str | None, str | None]:
    """Validate one discipline value using the existing conservative rules.

    The placeholder vocabulary is the same one already used for project and
    revision evidence; a native-origin field carrying ``N/A``, ``UNKNOWN`` or
    punctuation alone is not a usable discipline. Returns
    ``(normalized_value, problem)``.
    """
    text = str(value or "").strip()
    if not text:
        return None, "empty"
    compact = _compact_token(text)
    if compact in _PLACEHOLDER_COMPACT or not re.search(r"[A-Z0-9]", compact):
        return None, "placeholder"
    normalized = _norm(text)
    if not normalized:
        return None, "placeholder"
    return normalized, None


def _printed_identifier_problem(value: Any) -> str | None:
    """Return why a printed drawing identifier is not usable, or ``None``.

    The same placeholder vocabulary and canonical identifier normalisation used
    by the printed-identity rules apply. A filename-only value never reaches
    this helper as a printed identifier.
    """
    text = str(value or "").strip()
    if not text:
        return "missing"
    compact = _compact_token(text)
    normalized = norm_identifier(text)
    if (
        compact in _PLACEHOLDER_COMPACT
        or not re.search(r"[A-Z0-9]", normalized)
        or re.fullmatch(r"0+", normalized)
    ):
        return "placeholder"
    return None


def _equality_witnesses(
    left: _PageMeta,
    right: _PageMeta,
    relationship_project: str | None = None,
    relationship_discipline: str | None = None,
) -> dict[str, Any]:
    """Bounded equality witnesses retained in the read-only evidence package.

    Only canonicalised values are hashed. No raw project number, discipline or
    drawing identifier is exposed. The witnesses make an accepted equality claim
    checkable for internal consistency and mutation; independent re-computation
    against source bytes remains a separate, explicitly unverified state.
    """
    left_project = left.project_values[0] if len(left.project_values) == 1 else None
    right_project = right.project_values[0] if len(right.project_values) == 1 else None
    left_drawing = (
        norm_identifier(left.identifier) if left.identifier and not left.identifier_problem else None
    )
    right_drawing = (
        norm_identifier(right.identifier) if right.identifier and not right.identifier_problem else None
    )
    return {
        "version": EQUALITY_WITNESS_VERSION,
        "normalization": EQUALITY_WITNESS_NORMALIZATION,
        "project": {
            "source": _equality_witness("project", left_project),
            "target": _equality_witness("project", right_project),
            "relationship": _equality_witness("project", relationship_project),
        },
        "discipline": {
            "source": _equality_witness("discipline", left.discipline_normalized),
            "target": _equality_witness("discipline", right.discipline_normalized),
            "relationship": _equality_witness("discipline", relationship_discipline),
        },
        "drawing_identity": {
            "source": _equality_witness("drawing_identity", left_drawing),
            "target": _equality_witness("drawing_identity", right_drawing),
        },
    }


# ---------------------------------------------------------------------------
# Page metadata
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _PageMeta:
    page_uid: str
    page_index: int
    rotation: int
    stored_width_pt: float
    stored_height_pt: float
    rel_path: str
    source_sha256: str | None
    source_ok: bool
    identity_key: str | None
    identifier: str | None
    identity_agreement: str | None
    discipline: str | None
    identity_ok: bool
    identity_ambiguity: str | None
    identity_row_count: int
    identifier_problem: str | None
    text_evidence_origin: str | None
    titleblock_evidence_origin: str | None
    ocr_only_titleblock_identity: bool
    field_origins: Mapping[str, str]
    discipline_normalized: str | None
    discipline_problem: str | None
    project_values: tuple[str, ...]
    project_ambiguous: bool
    project_problem: str | None
    page_row: Mapping[str, Any]

    def to_public_dict(self) -> dict[str, Any]:
        """Safe metadata for the engine projection (no raw drawing number)."""
        return {
            "page_uid": self.page_uid,
            "page_index": self.page_index,
            "rotation": self.rotation,
            "stored_width_pt": round(self.stored_width_pt, 3),
            "stored_height_pt": round(self.stored_height_pt, 3),
            "source_sha256": self.source_sha256,
            "source_ok": self.source_ok,
            "drawing_identity_token": (
                _identity_token(self.identity_key) if self.identity_key else None
            ),
            "identity_agreement": self.identity_agreement,
            "discipline": self.discipline_normalized,
            "discipline_problem": self.discipline_problem,
            "identity_ok": self.identity_ok,
            "identity_ambiguity": self.identity_ambiguity,
            "identity_row_count": self.identity_row_count,
            "printed_identity_problem": self.identifier_problem,
            "text_evidence_origin": self.text_evidence_origin,
            "titleblock_evidence_origin": self.titleblock_evidence_origin,
            "ocr_only_titleblock_identity": self.ocr_only_titleblock_identity,
            "field_origins": dict(sorted(self.field_origins.items())),
            "discipline": self.discipline_normalized,
            "discipline_problem": self.discipline_problem,
            "project_values": list(self.project_values),
            "project_ambiguous": self.project_ambiguous,
            "project_problem": self.project_problem,
            "printed_identity_present": bool(self.identifier),
        }

    def to_authority_dict(self) -> dict[str, Any]:
        """Bounded authority record used by the verifier and evidence package."""
        return {
            "text_evidence_origin": self.text_evidence_origin,
            "titleblock_evidence_origin": self.titleblock_evidence_origin,
            "ocr_only_titleblock_identity": self.ocr_only_titleblock_identity,
            "identity_agreement": self.identity_agreement,
            "identity_ok": self.identity_ok,
            "identity_ambiguity_present": bool(self.identity_ambiguity),
            "identity_row_count": self.identity_row_count,
            "source_ok": self.source_ok,
            "printed_identity_present": bool(self.identifier),
            "printed_identity_problem": self.identifier_problem,
            "discipline_valid": (
                self.discipline_problem is None and bool(self.discipline_normalized)
            ),
            "discipline_problem": self.discipline_problem,
            "field_origins": {
                field: (self.field_origins.get(field) or "unknown")
                for field in _REQUIRED_NATIVE_FIELDS
                if self.field_origins
            },
            "project_value_count": len(self.project_values),
            "project_ambiguous": self.project_ambiguous,
            "project_problem": self.project_problem,
        }


def _identity_token(identity_key: str | None) -> str | None:
    if not identity_key:
        return None
    import hashlib

    return hashlib.sha256(f"drawing-identity\x00{identity_key}".encode("utf-8")).hexdigest()[:16]


def _load_page_meta(db: Any, run_id: str) -> dict[str, _PageMeta]:
    rows = list(
        db.conn.execute(
            """
            SELECT rp.page_uid, rp.page_index,
                   rf.rel_path, rf.sha256 AS run_file_sha256,
                   p.sha256 AS page_sha256, p.extraction_status, p.rotation,
                   p.crop_x1 - p.crop_x0 AS crop_w,
                   p.crop_y1 - p.crop_y0 AS crop_h,
                   p.*
            FROM run_pages rp
            JOIN run_files rf ON rf.run_file_id = rp.run_file_id
            JOIN pages p ON p.page_uid = rp.page_uid
            WHERE rp.run_id = ?
            ORDER BY rp.page_uid
            """,
            (run_id,),
        )
    )
    identities: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? "
        "ORDER BY page_uid, identity_key, rowid",
        (run_id,),
    ):
        # EV-9F: cross-page correspondence needs a printed identity the guard
        # has not rejected; a rejected number reads exactly like no number.
        identities[str(row["page_uid"])].append(dict(effective_identity(row)))

    fields_by_page: dict[str, dict[str, list[Mapping[str, Any]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for row in db.conn.execute(
        "SELECT page_uid, field_key, field_value, method, label_text "
        "FROM titleblock_fields "
        "WHERE run_id = ? ORDER BY page_uid, field_key, rowid",
        (run_id,),
    ):
        value = str(row["field_value"] or "").strip()
        if value:
            fields_by_page[str(row["page_uid"])][str(row["field_key"] or "")].append(
                dict(row)
            )

    out: dict[str, _PageMeta] = {}
    for row in rows:
        puid = str(row["page_uid"])
        identity_rows = identities.get(puid, [])
        identity = identity_rows[0] if identity_rows else None
        identity_variants = {
            (
                str(item.get("identity_key") or ""),
                str(item.get("full_identifier") or ""),
                str(item.get("agreement") or ""),
            )
            for item in identity_rows
        }
        identity_evidence: dict[str, Any] = {}
        if identity is not None:
            try:
                parsed = json.loads(identity.get("evidence_json") or "{}")
                if isinstance(parsed, Mapping):
                    identity_evidence = dict(parsed)
            except (TypeError, ValueError, json.JSONDecodeError):
                identity_evidence = {}
        raw_field_origins = identity_evidence.get("titleblock_field_origins")
        field_origins: dict[str, str] = {}
        if isinstance(raw_field_origins, Mapping):
            for key, origin in raw_field_origins.items():
                key_text = str(key or "").strip()
                origin_text = str(origin or "").strip().lower()
                if key_text and origin_text:
                    field_origins[key_text] = origin_text
        identity_ambiguity = str(identity_evidence.get("ambiguity") or "").strip() or None
        if identity_ambiguity is None:
            competing: set[str] = set()
            for hypothesis in identity_evidence.get("identifier_hypotheses") or ():
                if not isinstance(hypothesis, Mapping) or not hypothesis.get("admitted"):
                    continue
                if not str(hypothesis.get("source") or "").startswith("titleblock"):
                    continue
                normalized = str(hypothesis.get("normalized") or "").strip()
                if normalized:
                    competing.add(normalized)
            if len(competing) > 1:
                identity_ambiguity = (
                    "multiple competing title-block identifiers: "
                    + ", ".join(sorted(competing))
                )
        if len(identity_variants) > 1:
            identity_ambiguity = (
                identity_ambiguity
                or "multiple persisted drawing-identity rows disagree for this page"
            )

        agreement = str(identity.get("agreement") or "") if identity else ""
        full_identifier = (
            str(identity.get("full_identifier") or "").strip() if identity else ""
        )
        identity_ok = bool(
            identity
            and full_identifier
            and agreement in _PRINTED_IDENTITY_AGREEMENTS
            and identity_ambiguity is None
            and len(identity_variants) <= 1
        )

        page_sha = str(row["page_sha256"] or "")
        file_sha = str(row["run_file_sha256"] or "")
        page_index = int(row["page_index"] or 0)
        source_ok = bool(
            page_sha
            and file_sha
            and page_sha == file_sha
            and make_page_uid(page_sha, page_index) == puid
            and str(row["extraction_status"] or "") == PAGE_EXTRACTED
        )

        # The title block carries both a project number and a project name. The
        # number is the comparable identity; the name is presentation text and
        # must not make a single project look like two competing values. The
        # number is re-validated with the production project-evidence rule, so a
        # placeholder or unparseable value cannot become authority merely
        # because a separate project *name* field is native.
        project_values: set[str] = set()
        project_problem: str | None = None
        for item in fields_by_page[puid].get("project_number", ()):
            normalized, problem = _project_evidence(
                item.get("field_value"),
                method=item.get("method"),
                label_text=item.get("label_text"),
            )
            if normalized:
                project_values.add(normalized)
            elif problem and project_problem is None:
                project_problem = problem
        project_ambiguous = len(project_values) > 1
        identifier_problem = _printed_identifier_problem(full_identifier)
        raw_discipline = (
            str(identity.get("discipline") or "").strip() if identity else None
        )
        discipline_normalized, discipline_problem = _discipline_evidence(
            raw_discipline
        )
        out[puid] = _PageMeta(
            page_uid=puid,
            page_index=page_index,
            rotation=int(row["rotation"] or 0),
            stored_width_pt=float(row["crop_w"] or 0.0),
            stored_height_pt=float(row["crop_h"] or 0.0),
            rel_path=str(row["rel_path"] or ""),
            source_sha256=file_sha or None,
            source_ok=source_ok,
            identity_key=(
                str(identity.get("identity_key") or "").strip() or None
                if identity
                else None
            ),
            identifier=full_identifier or None,
            identity_agreement=agreement or None,
            discipline=raw_discipline or None,
            identity_ok=identity_ok,
            identity_ambiguity=identity_ambiguity,
            identity_row_count=len(identity_rows),
            identifier_problem=identifier_problem,
            text_evidence_origin=(
                str(identity_evidence.get("text_evidence_origin") or "").strip()
                or None
            ),
            titleblock_evidence_origin=(
                str(
                    identity_evidence.get("titleblock_evidence_origin") or ""
                ).strip()
                or None
            ),
            ocr_only_titleblock_identity=bool(
                identity_evidence.get("ocr_only_titleblock_identity")
            ),
            field_origins=field_origins,
            discipline_normalized=discipline_normalized,
            discipline_problem=discipline_problem,
            project_values=tuple(sorted(project_values)),
            project_ambiguous=project_ambiguous,
            project_problem=project_problem,
            page_row=dict(row),
        )
    return out


# ---------------------------------------------------------------------------
# Existing page relationship evidence
# ---------------------------------------------------------------------------


def _new_relationship() -> dict[str, Any]:
    return {
        "bases": set(),
        "shared_target_page_uids": set(),
        "shared_target_identifiers": set(),
        "project_values": set(),
        "discipline_values": set(),
        "comparison_count": 0,
        "details": [],
    }


def load_page_relationship_evidence(db: Any, run_id: str) -> dict[frozenset[str], dict[str, Any]]:
    """Read existing persisted page relationships (SELECT only).

    Two independent persisted sources are merged:

    * ``visual_comparisons.deterministic_json.relationship`` — the deterministic
      relationship payload already written by the native comparison, including
      the ``shared_section_reference_context`` that joins sibling quadrants;
    * the reconciled cross-drawing graph — resolved ``drawing_references_drawing``
      edges (never body mentions) as an additional independent relationship.

    A relationship record is only a *claim input*. It does not prove grid
    correspondence by itself.
    """
    evidence: dict[frozenset[str], dict[str, Any]] = defaultdict(_new_relationship)

    for row in db.conn.execute(
        "SELECT source_page_uid, target_page_uid, deterministic_json, comparison_id "
        "FROM visual_comparisons WHERE run_id = ? "
        "ORDER BY source_page_uid, target_page_uid, comparison_id",
        (run_id,),
    ):
        source = str(row["source_page_uid"] or "")
        target = str(row["target_page_uid"] or "")
        if not source or not target or source == target:
            continue
        pair = frozenset((source, target))
        record = evidence[pair]
        record["bases"].add(RELATIONSHIP_EXISTING_COMPARISON)
        record["comparison_count"] += 1
        try:
            payload = json.loads(row["deterministic_json"] or "{}")
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        if not isinstance(payload, Mapping):
            continue
        for key in ("source_project", "target_project"):
            value = _norm_project(payload.get(key))
            if value:
                record["project_values"].add(value)
        relationship = payload.get("relationship")
        if not isinstance(relationship, Mapping):
            continue
        basis = str(relationship.get("edge_basis") or "")
        if basis == RELATIONSHIP_SHARED_SECTION:
            record["bases"].add(RELATIONSHIP_SHARED_SECTION)
        for key in ("project", "discipline"):
            value = (
                _norm_project(relationship.get(key))
                if key == "project"
                else _norm(relationship.get(key))
            )
            if value:
                record[f"{key}_values"].add(value)
        for value in relationship.get("shared_target_page_uids") or ():
            if str(value or "").strip():
                record["shared_target_page_uids"].add(str(value))
        for value in relationship.get("shared_target_identifiers") or ():
            if str(value or "").strip():
                record["shared_target_identifiers"].add(str(value))
        record["details"].append(
            {
                "source": "visual_comparison",
                "edge_basis": basis or None,
                "shared_context_basis": relationship.get("shared_context_basis"),
                "element_mark": relationship.get("element_mark"),
                "properties": list(relationship.get("properties") or ()),
                "source_revision": relationship.get("source_revision"),
                "target_revision": relationship.get("target_revision"),
            }
        )

    try:
        graph = build_cross_drawing_graph(db, run_id)
    except Exception as exc:  # fail closed: no graph means no extra relationship
        graph = None
        graph_error = f"{type(exc).__name__}: {exc}"
    else:
        graph_error = None
    if graph is not None:
        for relationship in graph.relationships:
            if not relationship.is_resolved or not relationship.target_page_uid:
                continue
            source = str(relationship.source_page_uid or "")
            target = str(relationship.target_page_uid or "")
            if not source or source == target:
                continue
            pair = frozenset((source, target))
            record = evidence[pair]
            if relationship.edge_type == EDGE_DRAWING_REFERENCES:
                record["bases"].add(RELATIONSHIP_DRAWING_REFERENCE)
            elif relationship.edge_type == EDGE_DRAWING_MENTIONS:
                record["bases"].add(RELATIONSHIP_DRAWING_MENTION)
            else:
                continue
            record["details"].append(
                {
                    "source": "cross_drawing_graph",
                    "edge_type": relationship.edge_type,
                    "basis": relationship.basis,
                    "resolution_status": relationship.resolution_status,
                    "reference_type": relationship.reference_type,
                    "confidence": relationship.confidence,
                }
            )

    # The shared-section relationship is a *group* property: several sibling
    # plan pages call out the same section/detail sheet(s). CORE-Q11 already
    # uses this grouping, and it is the existing persisted evidence that joins
    # the four foundation-plan quadrants. Expand the group transitively so a
    # pair that has no direct comparison row (for example 011 <-> 013) still
    # carries the same independent shared-context relationship.
    groups: dict[tuple[str, ...], dict[str, Any]] = {}
    for pair, record in evidence.items():
        targets = tuple(sorted(record["shared_target_page_uids"]))
        if not targets:
            continue
        group = groups.setdefault(
            targets,
            {
                "pages": set(),
                "project_values": set(),
                "discipline_values": set(),
                "shared_target_identifiers": set(),
            },
        )
        group["pages"].update(pair)
        group["project_values"].update(record["project_values"])
        group["discipline_values"].update(record["discipline_values"])
        group["shared_target_identifiers"].update(
            record["shared_target_identifiers"]
        )
    for targets, group in groups.items():
        pages = sorted(group["pages"])
        for index, first in enumerate(pages):
            for second in pages[index + 1 :]:
                pair = frozenset((first, second))
                record = evidence[pair]
                record["bases"].add(RELATIONSHIP_SHARED_SECTION)
                record["shared_target_page_uids"].update(targets)
                record["shared_target_identifiers"].update(
                    group["shared_target_identifiers"]
                )
                record["project_values"].update(group["project_values"])
                record["discipline_values"].update(group["discipline_values"])
                record["details"].append(
                    {
                        "source": "shared_section_context_group",
                        "shared_target_page_uids": list(targets),
                    }
                )

    out: dict[frozenset[str], dict[str, Any]] = {}
    for pair, record in evidence.items():
        out[pair] = {
            "bases": sorted(record["bases"]),
            "shared_target_page_uids": sorted(record["shared_target_page_uids"]),
            "shared_target_identifiers": sorted(record["shared_target_identifiers"]),
            "project_values": sorted(record["project_values"]),
            "discipline_values": sorted(record["discipline_values"]),
            "comparison_count": int(record["comparison_count"]),
            "details": list(record["details"]),
            "graph_error": graph_error,
        }
    return out


# ---------------------------------------------------------------------------
# Page-scoped grid systems
# ---------------------------------------------------------------------------


def _axis_order(axis: AxisLabel) -> int:
    if axis.shape == AXIS_LABEL_SHAPE_LETTER_DIGITS and axis.ordinal is not None:
        return int(axis.ordinal)
    if axis.shape == AXIS_LABEL_SHAPE_LETTER:
        return ord(axis.label) - ord("A") + 1
    if axis.shape == AXIS_LABEL_SHAPE_DIGIT and axis.ordinal is not None:
        return int(axis.ordinal)
    return 0


def _labels_are_consecutive(left: AxisLabel, right: AxisLabel) -> bool:
    return _axis_order(right) - _axis_order(left) == 1


@dataclass
class _System:
    orientation: str
    edge: str
    family_key: str
    axes_by_label: dict[str, AxisObservation]
    spans_by_pair: dict[frozenset[str], GridAnnotation]
    labels: tuple[str, ...]
    label_axes: dict[str, AxisLabel]
    ambiguous_labels: set[str]
    duplicate_span_pairs: set[frozenset[str]]

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.orientation, self.edge, self.family_key)

    def axis_coordinate(self, label: str) -> float | None:
        observation = self.axes_by_label.get(label)
        if observation is None or observation.line is None:
            return None
        return float(observation.line.coordinate)

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "orientation": self.orientation,
            "edge": self.edge,
            "family_key": self.family_key,
            "labels": list(self.labels),
            "ambiguous_labels": sorted(self.ambiguous_labels),
            "measured_spans": [
                sorted(pair) for pair in sorted(self.spans_by_pair, key=lambda p: sorted(p))
            ],
            "duplicate_span_pairs": [
                sorted(pair) for pair in sorted(self.duplicate_span_pairs, key=lambda p: sorted(p))
            ],
        }


def _page_systems(page: PageClassification) -> dict[tuple[str, str, str], _System]:
    primary = [
        annotation
        for annotation in page.annotations
        if annotation.status == STATUS_GRID_AXIS_SPAN_CONFIRMED
        and annotation.role == "primary"
        and annotation.axis_a is not None
        and annotation.axis_b is not None
    ]
    grouped: dict[tuple[str, str, str], list[GridAnnotation]] = defaultdict(list)
    for annotation in primary:
        assert annotation.axis_a is not None and annotation.axis_b is not None
        key = (
            annotation.display_orientation,
            annotation.axis_a.edge,
            _family_key(annotation.axis_a.axis),
        )
        grouped[key].append(annotation)

    out: dict[tuple[str, str, str], _System] = {}
    for key, annotations in grouped.items():
        axes_by_label: dict[str, AxisObservation] = {}
        label_axes: dict[str, AxisLabel] = {}
        spans_by_pair: dict[frozenset[str], GridAnnotation] = {}
        duplicate_span_pairs: set[frozenset[str]] = set()
        ambiguous_labels: set[str] = set()
        for annotation in annotations:
            for observation in (annotation.axis_a, annotation.axis_b):
                assert observation is not None
                label = observation.axis.label
                label_axes[label] = observation.axis
                existing = axes_by_label.get(label)
                if existing is not None:
                    if (
                        existing.line is None
                        or observation.line is None
                        or abs(existing.line.coordinate - observation.line.coordinate)
                        > 0.75
                    ):
                        ambiguous_labels.add(label)
                else:
                    axes_by_label[label] = observation
            pair = frozenset(annotation.pair() or ())
            if not pair:
                continue
            if pair in spans_by_pair:
                duplicate_span_pairs.add(pair)
            else:
                spans_by_pair[pair] = annotation
        ordered_labels = tuple(
            sorted(
                axes_by_label,
                key=lambda label: (_axis_order(label_axes[label]), label),
            )
        )
        out[key] = _System(
            orientation=key[0],
            edge=key[1],
            family_key=key[2],
            axes_by_label=axes_by_label,
            spans_by_pair=spans_by_pair,
            labels=ordered_labels,
            label_axes=label_axes,
            ambiguous_labels=ambiguous_labels,
            duplicate_span_pairs=duplicate_span_pairs,
        )
    return out


def _competing_families_by_border(
    systems: Mapping[tuple[str, str, str], _System],
) -> dict[tuple[str, str], set[str]]:
    out: dict[tuple[str, str], set[str]] = defaultdict(set)
    for system in systems.values():
        out[(system.orientation, system.edge)].add(system.family_key)
    return out


def _has_multiple_runs(system: _System) -> bool:
    labels = system.labels
    if len(labels) < 2:
        return False
    gaps = 0
    for left, right in zip(labels, labels[1:]):
        if not _labels_are_consecutive(system.label_axes[left], system.label_axes[right]):
            gaps += 1
    return gaps > 0


def _contiguous_shared_interval(
    left: _System, right: _System, shared: Sequence[str]
) -> tuple[str, ...] | None:
    if len(shared) < MIN_CORRESPONDENCE_SHARED_AXES:
        return None
    ordered = tuple(
        sorted(shared, key=lambda label: (_axis_order(left.label_axes[label]), label))
    )
    # The interval must be consecutive on *both* pages and form one run.
    for a, b in zip(ordered, ordered[1:]):
        if not _labels_are_consecutive(left.label_axes[a], left.label_axes[b]):
            return None
        if not _labels_are_consecutive(right.label_axes[a], right.label_axes[b]):
            return None
    # Every label between the endpoints on each page must be shared.
    def _between(system: _System) -> set[str]:
        lo = _axis_order(system.label_axes[ordered[0]])
        hi = _axis_order(system.label_axes[ordered[-1]])
        return {
            label
            for label in system.labels
            if lo <= _axis_order(system.label_axes[label]) <= hi
        }

    if _between(left) != set(ordered) or _between(right) != set(ordered):
        return None
    return ordered


def _unresolved_state(
    page: PageClassification,
) -> tuple[bool, set[tuple[str, str, frozenset[str]]], list[dict[str, Any]]]:
    page_wide = False
    exact: set[tuple[str, str, frozenset[str]]] = set()
    observations: list[dict[str, Any]] = []
    for annotation in page.annotations:
        if annotation.status not in _UNRESOLVED_STATUSES:
            continue
        pair = annotation.pair()
        observations.append(
            {
                "status": annotation.status,
                "orientation": annotation.display_orientation,
                "edge": annotation.axis_a.edge if annotation.axis_a else None,
                "axis_pair": list(pair) if pair else None,
                "printed_value": annotation.printed_value,
                "scale_denominator": annotation.scale_denominator,
                "reason": "; ".join(annotation.reasons) if annotation.reasons else None,
                "annotation_key": annotation.annotation_key,
            }
        )
        if pair is None or annotation.axis_a is None:
            page_wide = True
            continue
        exact.add(
            (
                annotation.display_orientation,
                annotation.axis_a.edge,
                frozenset(pair),
            )
        )
    return page_wide, exact, observations


# ---------------------------------------------------------------------------
# Pair evaluation
# ---------------------------------------------------------------------------


def _authority_problem(meta: _PageMeta, side: str) -> tuple[str, str] | None:
    """Return why a page's identity/project authority is insufficient.

    The comparison uses the drawing number, the project *number* and the
    discipline. Each of those fields must carry its own native evidence; a
    native project *name* is not authority for the number, and a native drawing
    number is not authority for a fused/OCR project number. A filename-only or
    OCR-only identity can never establish a native correspondence.
    """
    if meta.identity_ambiguity:
        return (
            AMBIGUOUS_OR_COMPETING,
            f"the {side} page carries an ambiguous/competing drawing identity",
        )

    text_origin = (meta.text_evidence_origin or "").lower()
    if text_origin in _NON_NATIVE_FIELD_ORIGINS:
        return (
            INSUFFICIENT_EVIDENCE,
            f"the {side} page's title-block text evidence origin is "
            f"{text_origin}, not native",
        )
    if text_origin != "native":
        return (
            CORRESPONDENCE_CANDIDATE,
            f"the {side} page's title-block text evidence origin is not recorded "
            "as native",
        )

    titleblock_origin = (meta.titleblock_evidence_origin or "").lower()
    if meta.ocr_only_titleblock_identity or titleblock_origin in _NON_NATIVE_FIELD_ORIGINS:
        return (
            INSUFFICIENT_EVIDENCE,
            f"the {side} page's title-block identity is OCR-only/fused, not native",
        )
    if titleblock_origin != "native":
        return (
            CORRESPONDENCE_CANDIDATE,
            f"the {side} page's title-block identity origin is not recorded as "
            "native",
        )

    agreement = (meta.identity_agreement or "").lower()
    if agreement == "filename_only":
        return (
            INSUFFICIENT_EVIDENCE,
            f"the {side} page's drawing identity is filename-only, not a printed "
            "title-block identity",
        )
    if agreement not in _PRINTED_IDENTITY_AGREEMENTS:
        return (
            CORRESPONDENCE_CANDIDATE,
            f"the {side} page has no positively agreeing printed drawing identity",
        )
    if not meta.identity_ok or not meta.identifier:
        return (
            CORRESPONDENCE_CANDIDATE,
            f"the {side} page has no unambiguous current drawing identity",
        )
    if meta.identifier_problem:
        return (
            CORRESPONDENCE_CANDIDATE,
            f"the {side} page's printed drawing identifier is "
            f"{meta.identifier_problem} and is not usable identity",
        )

    for field in _REQUIRED_NATIVE_FIELDS:
        origin = (meta.field_origins.get(field) or "").lower()
        if origin in _NON_NATIVE_FIELD_ORIGINS:
            return (
                INSUFFICIENT_EVIDENCE,
                f"the {side} page's {field} field authority is {origin}, not native",
            )
        if origin != "native":
            return (
                CORRESPONDENCE_CANDIDATE,
                f"the {side} page's {field} field authority is not recorded as "
                "native",
            )
    if meta.discipline_problem:
        return (
            CORRESPONDENCE_CANDIDATE,
            f"the {side} page's discipline is {meta.discipline_problem} and is not "
            "usable discipline authority",
        )
    return None


def _project_authority_problem(meta: _PageMeta, side: str) -> tuple[str, str] | None:
    """Return why a page has no single usable canonical project number."""
    if meta.project_ambiguous:
        return (
            AMBIGUOUS_OR_COMPETING,
            f"the {side} page carries more than one different project number",
        )
    if meta.project_problem:
        return (
            CORRESPONDENCE_CANDIDATE,
            f"the {side} page's project number is {meta.project_problem} and is "
            "not usable project authority",
        )
    if len(meta.project_values) != 1:
        return (
            CORRESPONDENCE_CANDIDATE,
            f"the {side} page has no single usable project number",
        )
    return None


def _base_result(
    left_uid: str,
    right_uid: str,
    system: _System,
    left_meta: _PageMeta,
    right_meta: _PageMeta,
) -> dict[str, Any]:
    return {
        "version": GRID_CORRESPONDENCE_VERSION,
        "authority": GRID_CORRESPONDENCE_AUTHORITY,
        "classification": None,
        "system": system.to_public_dict(),
        "source_page_uid": left_uid,
        "target_page_uid": right_uid,
        "source_page_index": left_meta.page_index,
        "target_page_index": right_meta.page_index,
        "source_drawing_identity_token": (
            _identity_token(left_meta.identity_key) if left_meta.identity_key else None
        ),
        "target_drawing_identity_token": (
            _identity_token(right_meta.identity_key) if right_meta.identity_key else None
        ),
        "source_source_sha256": left_meta.source_sha256,
        "target_source_sha256": right_meta.source_sha256,
        "source_identity_ok": left_meta.identity_ok,
        "target_identity_ok": right_meta.identity_ok,
        "source_discipline": left_meta.discipline,
        "target_discipline": right_meta.discipline,
        "source_project_values": list(left_meta.project_values),
        "target_project_values": list(right_meta.project_values),
        "source_project_ambiguous": left_meta.project_ambiguous,
        "target_project_ambiguous": right_meta.project_ambiguous,
        "source_project_problem": left_meta.project_problem,
        "target_project_problem": right_meta.project_problem,
        "source_authority": left_meta.to_authority_dict(),
        "target_authority": right_meta.to_authority_dict(),
        "equality_witnesses": _equality_witnesses(left_meta, right_meta),
        "expected_source_check": None,
        "source_unresolved_observations": [],
        "target_unresolved_observations": [],
        "source_unresolved_page_wide": False,
        "target_unresolved_page_wide": False,
        "printed_drawing_identifiers_distinct": None,
        "shared_axis_labels": [],
        "shared_span_count": 0,
        "matched_spans": [],
        "value_differences": [],
        "value_agreement_observed": None,
        "q12_value_agreement_corroborated": None,
        "correspondence_mode": None,
        "correspondence_qualification": None,
        "value_independent_identity": None,
        "printed_value_used_for_correspondence": None,
        "correspondence_contract": None,
        "relationship": None,
        "independent_support": [],
        "consistency_gates": [],
        "derived_observations": [],
        "conflicts": [],
        "limitations": [],
        "refusal_reasons": [],
        "supporting_reasons": [],
    }


def _classify_result(
    result: dict[str, Any],
    classification: str,
    *,
    reason: str | None = None,
    conflict: str | None = None,
    limitation: str | None = None,
) -> dict[str, Any]:
    result["classification"] = classification
    if reason:
        if is_confirmed_classification(classification):
            result["supporting_reasons"].append(reason)
        else:
            result["refusal_reasons"].append(reason)
    if conflict:
        result["conflicts"].append(conflict)
    if limitation:
        result["limitations"].append(limitation)
    return result


def _evaluate_system_pair(
    left: _System,
    right: _System,
    left_page: PageClassification,
    right_page: PageClassification,
    left_meta: _PageMeta,
    right_meta: _PageMeta,
    relationship: Mapping[str, Any] | None,
    *,
    expected_source_sha256: Mapping[str, str] | None = None,
    correspondence_mode: str = CORRESPONDENCE_MODE_VALUE_AGREEMENT,
) -> dict[str, Any]:
    """Evaluate one page pair for one shared grid system.

    ``correspondence_mode`` selects the accepted CORE-Q12 value-agreement rule
    (default) or the additive CONSTRUCTION REVIEW-2 structural rule. The
    structural rule uses the same identity, scale, progression, ambiguity and
    relationship gates; it removes only the requirement that the printed span
    values agree, because those values are the property the comparator will
    examine.
    """
    if correspondence_mode not in CORRESPONDENCE_MODES:
        raise ValueError(f"unknown correspondence mode: {correspondence_mode}")
    result = _base_result(
        left_meta.page_uid, right_meta.page_uid, left, left_meta, right_meta
    )
    result["correspondence_mode"] = correspondence_mode
    result["relationship"] = _public_relationship(relationship)

    # The caller supplies the full page system map separately; competing-family
    # detection is attached after this function returns, because one page must
    # be evaluated against all of its confirmed systems, not just this pair.

    left_page_wide, left_exact, left_unresolved = _unresolved_state(left_page)
    right_page_wide, right_exact, right_unresolved = _unresolved_state(right_page)
    result["source_unresolved_observations"] = left_unresolved
    result["target_unresolved_observations"] = right_unresolved
    result["source_unresolved_page_wide"] = left_page_wide
    result["target_unresolved_page_wide"] = right_page_wide
    if left_page_wide or right_page_wide:
        return _classify_result(
            result,
            AMBIGUOUS_OR_COMPETING,
            conflict=(
                "a page carries an unresolved axis-identity observation with no "
                "resolved axis pair; it cannot be proven unrelated to this system"
            ),
        )

    shared = sorted(
        set(left.labels) & set(right.labels),
        key=lambda label: (_axis_order(left.label_axes[label]), label),
    )
    result["shared_axis_labels"] = shared
    if len(shared) < MIN_CORRESPONDENCE_SHARED_AXES:
        return _classify_result(
            result,
            INSUFFICIENT_EVIDENCE,
            reason=(
                f"only {len(shared)} shared canonical axis label(s); at least "
                f"{MIN_CORRESPONDENCE_SHARED_AXES} are required for two "
                "independent spans"
            ),
        )

    interval = _contiguous_shared_interval(left, right, shared)
    if interval is None:
        return _classify_result(
            result,
            INSUFFICIENT_EVIDENCE,
            reason=(
                "the shared canonical axis labels do not form one contiguous "
                "interval on both pages"
            ),
        )
    result["shared_axis_labels"] = list(interval)
    if len(interval) - 1 < MIN_CORRESPONDENCE_SHARED_SPANS:
        return _classify_result(
            result,
            INSUFFICIENT_EVIDENCE,
            reason="a single shared span is not sufficient correspondence evidence",
        )

    if left.ambiguous_labels & set(interval) or right.ambiguous_labels & set(interval):
        return _classify_result(
            result,
            AMBIGUOUS_OR_COMPETING,
            conflict="a shared axis label has more than one incompatible native grid line",
        )

    if left.duplicate_span_pairs or right.duplicate_span_pairs:
        # Only a duplicate on a shared interval matters.
        shared_pairs = {
            frozenset((interval[index], interval[index + 1]))
            for index in range(len(interval) - 1)
        }
        if (left.duplicate_span_pairs | right.duplicate_span_pairs) & shared_pairs:
            return _classify_result(
                result,
                AMBIGUOUS_OR_COMPETING,
                conflict="a shared axis pair has more than one primary confirmed observation",
            )

    # An unresolved same-pair reading on either page is competing evidence.
    shared_exact = {
        (left.orientation, left.edge, frozenset(pair))
        for pair in (
            (interval[index], interval[index + 1])
            for index in range(len(interval) - 1)
        )
    }
    if left_exact & shared_exact or right_exact & shared_exact:
        return _classify_result(
            result,
            AMBIGUOUS_OR_COMPETING,
            conflict=(
                "a page carries an unresolved reading for a shared axis pair; it "
                "cannot be proven unrelated to the confirmed span"
            ),
        )

    # Compare every shared consecutive span. In value-agreement mode the printed
    # values are a correspondence gate (the accepted CORE-Q12 rule). In
    # value-independent mode they are the property the comparator will examine:
    # a difference is recorded, never used to refuse the correspondence.
    spans: list[dict[str, Any]] = []
    value_differences: list[dict[str, Any]] = []
    value_agreement = True
    q12_corroborated = True
    scale_denominators: set[int] = set()
    progression_signs: set[int] = set()
    for index in range(len(interval) - 1):
        pair = frozenset((interval[index], interval[index + 1]))
        left_annotation = left.spans_by_pair.get(pair)
        right_annotation = right.spans_by_pair.get(pair)
        if left_annotation is None or right_annotation is None:
            return _classify_result(
                result,
                INSUFFICIENT_EVIDENCE,
                reason=(
                    "at least one shared consecutive axis pair has no primary "
                    "confirmed grid span on both pages"
                ),
            )
        if (
            left_annotation.grid_line_span_mm is None
            or right_annotation.grid_line_span_mm is None
            or left_annotation.scale_denominator is None
            or right_annotation.scale_denominator is None
        ):
            return _classify_result(
                result,
                INSUFFICIENT_EVIDENCE,
                reason="a shared span is missing its grid-line span or declared scale",
            )

        value_difference = _relative_difference(
            left_annotation.printed_value, right_annotation.printed_value
        )
        value_mm_difference = abs(
            float(left_annotation.printed_value)
            - float(right_annotation.printed_value)
        )
        spacing_difference = _relative_difference(
            left_annotation.grid_line_span_mm, right_annotation.grid_line_span_mm
        )
        # CORE-Q12 value-agreement tolerances. They are tracked separately so a
        # structurally qualified record truthfully reports whether the accepted
        # rule would also have corroborated it.
        q12_value_agrees = (
            value_difference <= GRID_CORRESPONDENCE_SPACING_TOLERANCE
        )
        q12_spacing_agrees = (
            spacing_difference <= GRID_CORRESPONDENCE_SPACING_TOLERANCE
        )
        if correspondence_mode == CORRESPONDENCE_MODE_VALUE_AGREEMENT:
            if not q12_value_agrees:
                return _classify_result(
                    result,
                    AMBIGUOUS_OR_COMPETING,
                    conflict=(
                        "the two pages print different values for the same shared axis "
                        "pair"
                    ),
                )
            if not q12_spacing_agrees:
                return _classify_result(
                    result,
                    AMBIGUOUS_OR_COMPETING,
                    conflict=(
                        "the scale-normalised native grid spacings disagree for a "
                        "shared axis pair"
                    ),
                )
        else:
            # CONSTRUCTION REVIEW-2: the correspondence is established by
            # independent structure. The printed value is the property under
            # investigation, not an identity or refusal criterion.
            value_agrees = (
                value_mm_difference <= GRID_VALUE_COMPARISON_TOLERANCE_MM
            )
            if not value_agrees:
                value_agreement = False
                value_differences.append(
                    {
                        "axis_pair": [interval[index], interval[index + 1]],
                        "source_printed_value": _round(
                            left_annotation.printed_value, 3
                        ),
                        "target_printed_value": _round(
                            right_annotation.printed_value, 3
                        ),
                        "difference_mm": _round(value_mm_difference, 3),
                        "relative_difference": _round(value_difference, 9),
                        "source_scale_denominator": int(
                            left_annotation.scale_denominator
                        ),
                        "target_scale_denominator": int(
                            right_annotation.scale_denominator
                        ),
                    }
                )
            elif not q12_spacing_agrees:
                # Both pages claim the same value but draw a different native
                # spacing. That is an internal geometry inconsistency, not a
                # value comparison; fail closed.
                return _classify_result(
                    result,
                    AMBIGUOUS_OR_COMPETING,
                    conflict=(
                        "the scale-normalised native grid spacings disagree for a "
                        "shared axis pair"
                    ),
                )
            if not (q12_value_agrees and q12_spacing_agrees):
                q12_corroborated = False

        left_coord_a = left.axis_coordinate(interval[index])
        left_coord_b = left.axis_coordinate(interval[index + 1])
        right_coord_a = right.axis_coordinate(interval[index])
        right_coord_b = right.axis_coordinate(interval[index + 1])
        if None in (left_coord_a, left_coord_b, right_coord_a, right_coord_b):
            return _classify_result(
                result,
                INSUFFICIENT_EVIDENCE,
                reason="a shared axis has no native grid-line coordinate",
            )
        assert left_coord_a is not None and left_coord_b is not None
        assert right_coord_a is not None and right_coord_b is not None
        left_sep = abs(left_coord_b - left_coord_a)
        right_sep = abs(right_coord_b - right_coord_a)
        if min(left_sep, right_sep) <= MIN_AXIS_SEPARATION_PT:
            return _classify_result(
                result,
                AMBIGUOUS_OR_COMPETING,
                conflict="two neighbouring shared axes are not distinguishable",
            )
        left_sign = 1 if left_coord_b > left_coord_a else -1
        right_sign = 1 if right_coord_b > right_coord_a else -1
        progression_signs.add(left_sign * right_sign)
        scale_denominators.add(int(left_annotation.scale_denominator))
        scale_denominators.add(int(right_annotation.scale_denominator))

        spans.append(
            {
                "axis_pair": [interval[index], interval[index + 1]],
                "printed_value": round(float(left_annotation.printed_value), 3),
                "source_printed_value": round(float(left_annotation.printed_value), 3),
                "target_printed_value": round(float(right_annotation.printed_value), 3),
                "source_scale_denominator": int(left_annotation.scale_denominator),
                "target_scale_denominator": int(right_annotation.scale_denominator),
                "source_grid_line_span_mm": _round(left_annotation.grid_line_span_mm, 3),
                "target_grid_line_span_mm": _round(right_annotation.grid_line_span_mm, 3),
                "spacing_relative_difference": _round(spacing_difference, 9),
                "value_relative_difference": _round(value_difference, 9),
                "source_grid_relative_error": _round(
                    left_annotation.grid_relative_error, 9
                ),
                "target_grid_relative_error": _round(
                    right_annotation.grid_relative_error, 9
                ),
                "source_grid_line_coordinates": [
                    _round(left_coord_a, 3),
                    _round(left_coord_b, 3),
                ],
                "target_grid_line_coordinates": [
                    _round(right_coord_a, 3),
                    _round(right_coord_b, 3),
                ],
                "source_annotation_key": left_annotation.annotation_key,
                "target_annotation_key": right_annotation.annotation_key,
                "source_view_key": left_annotation.view_key,
                "target_view_key": right_annotation.view_key,
            }
        )

    result["shared_span_count"] = len(spans)
    result["matched_spans"] = spans
    result["value_differences"] = value_differences
    result["value_agreement_observed"] = bool(value_agreement)
    result["q12_value_agreement_corroborated"] = bool(
        correspondence_mode == CORRESPONDENCE_MODE_VALUE_AGREEMENT
        or q12_corroborated
    )
    result["derived_observations"] = [
        "printed values (observed, not identity)",
        "declared scale denominators",
        "scale-normalised native grid spacing",
        "native grid-line coordinates",
        "annotation/view identities",
        "axis label ordinals",
    ]
    if -1 in progression_signs:
        return _classify_result(
            result,
            AMBIGUOUS_OR_COMPETING,
            conflict=(
                "the shared axis labels progress in opposite stored-coordinate "
                "directions; a reversed/mirrored view cannot be accepted as the "
                "same orientation"
            ),
        )
    if len(scale_denominators) > 1:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation=(
                "the paired pages use different declared scale cohorts; the "
                "scale-normalised spacings agree, but the same physical scale is "
                "not proven"
            ),
        )

    # Source identity and expected-hash check. ``source_ok`` is internal run
    # consistency; an explicit expected hash is agreement with the supplied
    # source set. Neither proves the current bytes on disk, which is recorded
    # separately by the package builder.
    result["source_authority"] = left_meta.to_authority_dict()
    result["target_authority"] = right_meta.to_authority_dict()
    if not left_meta.source_ok or not right_meta.source_ok:
        return _classify_result(
            result,
            INSUFFICIENT_EVIDENCE,
            reason="a page's persisted source identity is not current",
        )
    expected_state = {
        "supplied": bool(expected_source_sha256),
        "source_expected": False,
        "target_expected": False,
        "source_matches": None,
        "target_matches": None,
    }
    if expected_source_sha256:
        for side, meta in (("source", left_meta), ("target", right_meta)):
            expected = expected_source_sha256.get(meta.page_uid)
            expected_state[f"{side}_expected"] = bool(expected)
            expected_state[f"{side}_matches"] = (
                bool(expected) and expected == meta.source_sha256
            )
            if expected and expected != meta.source_sha256:
                result["expected_source_check"] = expected_state
                return _classify_result(
                    result,
                    INSUFFICIENT_EVIDENCE,
                    reason=f"the {side} page's source document changed after the run",
                )
    result["expected_source_check"] = expected_state

    # Drawing identity and per-field authority. A native project *name* is not
    # authority for a fused/OCR project *number*, and a native drawing number is
    # not authority for any other field.
    for meta, side in ((left_meta, "source"), (right_meta, "target")):
        problem = _authority_problem(meta, side)
        if problem is not None:
            classification, reason = problem
            if classification == AMBIGUOUS_OR_COMPETING:
                return _classify_result(result, classification, conflict=reason)
            return _classify_result(result, classification, reason=reason)

    # Relationship evidence. A relationship claim is not proof; it must carry
    # the already-validated project/discipline from the shared-section context.
    relationship = relationship or {}
    bases = set(relationship.get("bases") or ())
    result["relationship"] = _public_relationship(relationship)
    if not bases:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation="no existing independent page relationship joins the pair",
        )
    confirming = bases & _CONFIRMING_RELATIONSHIP_BASES
    if not confirming:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation=(
                "the pair is joined only by a weaker relationship basis "
                f"({', '.join(sorted(bases))}); shared-section context is required "
                "for confirmation"
            ),
        )

    # A basis string alone is not relationship evidence. The shared-section
    # relationship must carry a genuine, non-empty set of shared target pages
    # that are distinct from both compared pages. The count is derived from that
    # set, not accepted as an independent number.
    shared_targets = sorted(
        {
            str(value).strip()
            for value in relationship.get("shared_target_page_uids") or ()
            if str(value).strip()
        }
    )
    if not shared_targets:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation=(
                "the shared-section relationship carries no shared target page "
                "evidence; a basis label alone is not proof"
            ),
        )
    shared_target_identifiers = sorted(
        {
            str(value).strip()
            for value in relationship.get("shared_target_identifiers") or ()
            if str(value).strip()
        }
    )
    if not shared_target_identifiers:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation=(
                "the shared-section relationship names no printed shared "
                "section/detail identifier; the target count is not backed by "
                "actual identifiers"
            ),
        )
    if left_meta.page_uid in shared_targets or right_meta.page_uid in shared_targets:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation=(
                "the shared target set includes one of the compared pages; it is "
                "not an independent shared context"
            ),
        )

    relationship_projects: set[str] = set()
    relationship_project_problem: str | None = None
    for value in relationship.get("project_values") or ():
        normalized, problem = _project_evidence(value)
        if normalized:
            relationship_projects.add(normalized)
        elif problem:
            relationship_project_problem = problem
    relationship_disciplines: set[str] = set()
    relationship_discipline_problem: str | None = None
    for value in relationship.get("discipline_values") or ():
        normalized, problem = _discipline_evidence(value)
        if normalized:
            relationship_disciplines.add(normalized)
        elif problem:
            relationship_discipline_problem = problem
    if (
        relationship_project_problem
        or relationship_discipline_problem
        or len(relationship_projects) != 1
        or len(relationship_disciplines) != 1
    ):
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation=(
                "the shared-section relationship does not carry one usable "
                "canonical project and one usable discipline"
            ),
        )
    relationship_project = next(iter(relationship_projects))
    relationship_discipline = next(iter(relationship_disciplines))

    # A missing project number is not agreement. Each page must carry exactly
    # one usable canonical project number, equal to the relationship project.
    for meta, side in ((left_meta, "source"), (right_meta, "target")):
        problem = _project_authority_problem(meta, side)
        if problem is not None:
            classification, reason = problem
            if classification == AMBIGUOUS_OR_COMPETING:
                return _classify_result(result, classification, conflict=reason)
            return _classify_result(result, classification, reason=reason)
    result["source_project_value"] = left_meta.project_values[0]
    result["target_project_value"] = right_meta.project_values[0]
    result["relationship_project_value"] = relationship_project

    if left_meta.project_values != (relationship_project,):
        return _classify_result(
            result,
            AMBIGUOUS_OR_COMPETING,
            conflict="the source page's project field disagrees with the relationship",
        )
    if right_meta.project_values != (relationship_project,):
        return _classify_result(
            result,
            AMBIGUOUS_OR_COMPETING,
            conflict="the target page's project field disagrees with the relationship",
        )
    if left_meta.project_values != right_meta.project_values:
        return _classify_result(
            result,
            UNSUPPORTED,
            conflict="the two pages belong to different projects",
        )

    # A placeholder or empty discipline is not made authoritative by a native
    # field origin. Each side must carry one usable canonical discipline equal to
    # the relationship discipline.
    for meta, side in ((left_meta, "source"), (right_meta, "target")):
        if meta.discipline_problem:
            return _classify_result(
                result,
                CORRESPONDENCE_CANDIDATE,
                limitation=(
                    f"the {side} page's discipline is {meta.discipline_problem} and "
                    "is not usable discipline authority"
                ),
            )
    left_discipline = left_meta.discipline_normalized
    right_discipline = right_meta.discipline_normalized
    if left_discipline != relationship_discipline:
        return _classify_result(
            result,
            AMBIGUOUS_OR_COMPETING,
            conflict="the source page's discipline disagrees with the relationship",
        )
    if right_discipline != relationship_discipline:
        return _classify_result(
            result,
            AMBIGUOUS_OR_COMPETING,
            conflict="the target page's discipline disagrees with the relationship",
        )
    if not left_discipline or not right_discipline:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation="one page has no persisted drawing discipline",
        )
    if not left_meta.identity_ok or not right_meta.identity_ok:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation="one page has no unambiguous current drawing identity",
        )

    # Coordinate frames must be compatible for a confirmation. A shared display
    # orientation/edge already implies this; the explicit rotation check records
    # the limitation rather than hiding it.
    if left_meta.rotation != right_meta.rotation:
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation="the pages use different stored rotation frames",
        )
    if _has_multiple_runs(left) or _has_multiple_runs(right):
        return _classify_result(
            result,
            CORRESPONDENCE_CANDIDATE,
            limitation=(
                "a page's confirmed axis sequence has a gap; another grid system "
                "cannot be excluded"
            ),
        )

    # Independence is recorded explicitly. Only the two page-scoped native
    # classifications and the already-existing shared-section relationship are
    # independent support. Project/discipline agreement and current source
    # identity are preconditions of that relationship, and the span values are
    # derived from the same classifier output; they are listed as consistency
    # gates, not counted again as corroboration.
    result["equality_witnesses"] = _equality_witnesses(
        left_meta, right_meta, relationship_project, relationship_discipline
    )
    result["printed_drawing_identifiers_distinct"] = bool(
        left_meta.identifier
        and right_meta.identifier
        and not left_meta.identifier_problem
        and not right_meta.identifier_problem
        and norm_identifier(left_meta.identifier)
        != norm_identifier(right_meta.identifier)
    )
    result["independent_support"] = [
        f"relationship:{basis}" for basis in sorted(confirming)
    ] + [
        "independent page-scoped native grid classification: source",
        "independent page-scoped native grid classification: target",
    ]
    result["consistency_gates"] = [
        "project/discipline agreement with the shared-section relationship",
        "current persisted source identity",
        "native printed drawing identity and field authority",
        "shared canonical axis labels: " + ", ".join(interval),
        f"{len(spans)} matched native grid spans",
        (
            "scale-normalised spacing agreement within 0.1 %"
            if value_agreement
            else "printed span values differ; they are not a correspondence gate"
        ),
    ]
    result["subject_identity_is_value_independent"] = True
    if correspondence_mode == CORRESPONDENCE_MODE_VALUE_INDEPENDENT:
        # The printed values are the property under investigation. They are
        # recorded as observed value inputs and are deliberately absent from the
        # identity inputs. A difference therefore cannot refuse the
        # correspondence; it is left for the unchanged comparator.
        result["correspondence_qualification"] = "value_independent_structural"
        result["value_independent_identity"] = True
        result["printed_value_used_for_correspondence"] = False
        result["correspondence_contract"] = build_correspondence_contract(
            qualification="value_independent_structural",
            qualification_version=VALUE_INDEPENDENT_GRID_CORRESPONDENCE_VERSION,
            documentary_navigation=True,
            view_relationship=False,
            region_assembly=False,
            type_level_subject=True,
            engineering_property=True,
            comparison_eligible=True,
            identity_inputs=(
                "page-scoped native grid-axis classification: source",
                "page-scoped native grid-axis classification: target",
                "shared contiguous canonical axis interval",
                "native grid-line coordinates",
                "declared scale denominator",
                "stored-coordinate progression direction",
                "native project number",
                "native discipline",
                "native printed drawing identity",
                "existing shared-section page relationship",
                "shared section/detail target identifiers",
            ),
            observed_value_inputs=(
                "printed span values",
                "native grid-line span in millimetres",
            ),
            refusal_reasons=(
                "a shared span's own printed value and native geometry must "
                "already agree within the CORE-Q10 tolerance"
            ),
            provenance={
                "primary_subject_identity": "canonical_axis_pair+orientation",
                "value_inputs": [
                    "printed span values",
                    "native grid-line span in millimetres",
                ],
                "identity_value_inputs": [],
                "q12_value_agreement_corroborated": result[
                    "q12_value_agreement_corroborated"
                ],
                "value_difference_count": len(value_differences),
                "value_differences": list(value_differences),
            },
        )
        return _classify_result(
            result,
            CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT,
            reason=(
                "two pages independently classify a contiguous shared axis "
                "interval from native grid lines; the shared scale cohort, "
                "coordinate progression, native project/discipline/drawing "
                "identity and an existing shared-section page relationship are "
                "value-independent, so correspondence does not require the "
                "printed span values to agree. The values are compared afterwards "
                "by the existing comparator"
            ),
        )

    result["correspondence_qualification"] = "value_agreement"
    result["value_independent_identity"] = True
    result["printed_value_used_for_correspondence"] = True
    result["correspondence_contract"] = build_correspondence_contract(
        qualification="value_agreement",
        qualification_version=GRID_CORRESPONDENCE_VERSION,
        documentary_navigation=True,
        view_relationship=False,
        region_assembly=False,
        type_level_subject=True,
        engineering_property=True,
        comparison_eligible=True,
        identity_inputs=(
            "page-scoped native grid-axis classification: source",
            "page-scoped native grid-axis classification: target",
            "shared contiguous canonical axis interval",
            "native grid-line coordinates",
            "declared scale denominator",
            "stored-coordinate progression direction",
            "native project number",
            "native discipline",
            "native printed drawing identity",
            "existing shared-section page relationship",
            "shared section/detail target identifiers",
        ),
        # The accepted CORE-Q12 rule uses the printed values as an additional
        # correspondence gate. They are declared here, and the identity inputs
        # above deliberately do not contain them, so the subject identity is still
        # the value-independent canonical axis pair.
        observed_value_inputs=(
            "printed span values",
            "native grid-line span in millimetres",
        ),
        provenance={
            "primary_subject_identity": "canonical_axis_pair+orientation",
            "value_agreement_gate": True,
            "identity_value_inputs": [],
        },
    )
    return _classify_result(
        result,
        CORRESPONDENCE_CONFIRMED,
        reason=(
            "two pages independently classify a contiguous shared axis interval "
            "from native grid lines, the scale-normalised spacings agree, the "
            "source/identity authority is current and native, and an existing "
            "shared-section page relationship independently joins the pair"
        ),
    )


def _public_relationship(relationship: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if not relationship:
        return None
    targets = sorted(
        {
            str(value).strip()
            for value in relationship.get("shared_target_page_uids") or ()
            if str(value).strip()
        }
    )
    identifiers = sorted(
        {
            str(value).strip()
            for value in relationship.get("shared_target_identifiers") or ()
            if str(value).strip()
        }
    )
    return {
        "bases": list(relationship.get("bases") or ()),
        "shared_section_context": RELATIONSHIP_SHARED_SECTION
        in set(relationship.get("bases") or ()),
        "shared_target_page_uids": targets,
        "shared_target_page_count": len(targets),
        "shared_target_set_witness": _set_witness(
            "shared-target-pages", targets
        ),
        "shared_target_identifier_count": len(identifiers),
        "shared_target_identifier_set_witness": _set_witness(
            "shared-target-identifiers", identifiers
        ),
        "project_values": list(relationship.get("project_values") or ()),
        "discipline_values": list(relationship.get("discipline_values") or ()),
        "comparison_count": int(relationship.get("comparison_count") or 0),
        "details": list(relationship.get("details") or ()),
        "graph_error": relationship.get("graph_error"),
    }


def _pair_classification(records: Sequence[dict[str, Any]]) -> str:
    """Conservative pair-level view across all systems of one page pair.

    A hard conflict outranks a confirmation: if one system on the pair is
    ambiguous, the pair must not be presented as cleanly confirmed. Otherwise a
    confirmation outranks a missing-evidence classification.
    """
    classifications = {str(item["classification"]) for item in records}
    if AMBIGUOUS_OR_COMPETING in classifications:
        return AMBIGUOUS_OR_COMPETING
    if CORRESPONDENCE_CONFIRMED in classifications:
        return CORRESPONDENCE_CONFIRMED
    if CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT in classifications:
        return CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT
    if CORRESPONDENCE_CANDIDATE in classifications:
        return CORRESPONDENCE_CANDIDATE
    if INSUFFICIENT_EVIDENCE in classifications:
        return INSUFFICIENT_EVIDENCE
    return UNSUPPORTED


def _pair_summary(records: Sequence[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = defaultdict(int)
    for item in records:
        counts[str(item["classification"])] += 1
    return {
        "classification": _pair_classification(records),
        "system_count": len(records),
        "classifications": dict(sorted(counts.items())),
        "systems": [
            {
                "system": item["system"],
                "classification": item["classification"],
                "shared_axis_labels": item["shared_axis_labels"],
                "shared_span_count": item["shared_span_count"],
                "relationship_bases": (
                    (item.get("relationship") or {}).get("bases")
                    if item.get("relationship")
                    else []
                ),
                "refusal_reasons": item["refusal_reasons"],
                "conflicts": item["conflicts"],
                "limitations": item["limitations"],
                "correspondence_qualification": item.get(
                    "correspondence_qualification"
                ),
                "value_agreement_observed": item.get("value_agreement_observed"),
                "q12_value_agreement_corroborated": item.get(
                    "q12_value_agreement_corroborated"
                ),
                "value_difference_count": len(item.get("value_differences") or ()),
                "printed_value_used_for_correspondence": item.get(
                    "printed_value_used_for_correspondence"
                ),
            }
            for item in records
        ],
    }


def build_grid_correspondence(
    db: Any,
    run_id: str,
    *,
    page_pairs: Iterable[Sequence[str]] | None = None,
    page_relationships: Mapping[frozenset[str], Mapping[str, Any]] | None = None,
    expected_source_sha256: Mapping[str, str] | None = None,
    correspondence_mode: str = CORRESPONDENCE_MODE_VALUE_AGREEMENT,
) -> dict[str, Any]:
    """Build the read-only cross-page grid-system correspondence projection.

    Parameters
    ----------
    db:
        A ``Database``-compatible object with a ``conn`` SQLite connection.
    run_id:
        One persisted analysis run.
    page_pairs:
        Optional explicit page pairs to evaluate. By default every unordered
        pair that shares at least one confirmed grid system is evaluated.
    page_relationships:
        Optional pre-built relationship evidence (same shape as
        :func:`load_page_relationship_evidence`). When omitted, the persisted
        comparison payloads and cross-drawing graph are read.
    expected_source_sha256:
        Optional current source hashes keyed by ``page_uid``. A mismatch marks
        the pair ``INSUFFICIENT_EVIDENCE`` (changed source).
    correspondence_mode:
        ``value_agreement`` (default) is the accepted CORE-Q12 rule.
        ``value_independent`` applies the additive CONSTRUCTION REVIEW-2
        structural rule and emits ``CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT``
        records. It never changes the default rule.

    The function issues SELECT statements only and never writes a
    ``visual_comparison``, ``visual_finding``, subject identity or review row.
    """
    if correspondence_mode not in CORRESPONDENCE_MODES:
        raise ValueError(f"unknown correspondence mode: {correspondence_mode}")
    meta = _load_page_meta(db, run_id)
    relationships = (
        dict(page_relationships)
        if page_relationships is not None
        else load_page_relationship_evidence(db, run_id)
    )

    pages: dict[str, PageClassification] = {}
    systems_by_page: dict[str, dict[tuple[str, str, str], _System]] = {}
    competing_by_page: dict[str, set[tuple[str, str]]] = {}
    for puid in sorted(meta):
        page = classify_page_grid_axes(
            db, run_id, puid, page_row=meta[puid].page_row
        )
        pages[puid] = page
        systems_by_page[puid] = _page_systems(page)
        competing: set[tuple[str, str]] = set()
        for border, families in _competing_families_by_border(
            systems_by_page[puid]
        ).items():
            if len(families) > 1:
                competing.add(border)
        competing_by_page[puid] = competing

    if page_pairs is None:
        keys: dict[tuple[str, str, str], list[str]] = defaultdict(list)
        for puid, systems in systems_by_page.items():
            for key in systems:
                keys[key].append(puid)
        candidate_pairs: list[tuple[str, str]] = []
        for key, page_uids in sorted(keys.items()):
            ordered = sorted(page_uids)
            for index, first in enumerate(ordered):
                for second in ordered[index + 1 :]:
                    candidate_pairs.append((first, second))
        # Deterministic, de-duplicated pair list.
        pairs = sorted(set(candidate_pairs))
    else:
        pairs = sorted(
            {
                tuple(sorted((str(pair[0]), str(pair[1]))))
                for pair in page_pairs
                if len(pair) == 2 and str(pair[0]) != str(pair[1])
            }
        )

    records: list[dict[str, Any]] = []
    for source_uid, target_uid in pairs:
        if source_uid not in meta or target_uid not in meta:
            continue
        left_systems = systems_by_page.get(source_uid) or {}
        right_systems = systems_by_page.get(target_uid) or {}
        shared_keys = sorted(set(left_systems) & set(right_systems))
        pair_relationship = relationships.get(frozenset((source_uid, target_uid)))
        if not shared_keys:
            base = _base_result(
                source_uid,
                target_uid,
                _empty_system(),
                meta[source_uid],
                meta[target_uid],
            )
            base["relationship"] = _public_relationship(pair_relationship)
            base["page_pair"] = [source_uid, target_uid]
            records.append(
                _classify_result(
                    base,
                    UNSUPPORTED,
                    reason=(
                        "the two pages have no confirmed native grid system with "
                        "the same orientation, border and axis family"
                    ),
                )
            )
            continue
        for key in shared_keys:
            left = left_systems[key]
            right = right_systems[key]
            result = _evaluate_system_pair(
                left,
                right,
                pages[source_uid],
                pages[target_uid],
                meta[source_uid],
                meta[target_uid],
                pair_relationship,
                expected_source_sha256=expected_source_sha256,
                correspondence_mode=correspondence_mode,
            )
            # Attach the caller-level competing-family view. A page with two
            # confirmed families on one border makes every correspondence on
            # that border ambiguous, not just one arbitrary family.
            if (
                (left.orientation, left.edge) in competing_by_page.get(source_uid, set())
                or (left.orientation, left.edge)
                in competing_by_page.get(target_uid, set())
            ):
                result["classification"] = AMBIGUOUS_OR_COMPETING
                result["conflicts"].append(
                    "one page carries more than one confirmed axis family on the "
                    "same border; the grid system is not unique"
                )
                result["refusal_reasons"].append(
                    "competing confirmed grid families on the same border"
                )
            result["page_pair"] = [source_uid, target_uid]
            records.append(result)

    pair_records: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        pair_records[tuple(record["page_pair"])].append(record)

    pair_projection = []
    for pair in sorted(pair_records):
        pair_projection.append(
            {
                "source_page_uid": pair[0],
                "target_page_uid": pair[1],
                "source_page_index": pair_records[pair][0]["source_page_index"],
                "target_page_index": pair_records[pair][0]["target_page_index"],
                **_pair_summary(pair_records[pair]),
            }
        )

    by_classification: dict[str, int] = defaultdict(int)
    for record in records:
        by_classification[str(record["classification"])] += 1
    pair_by_classification: dict[str, int] = defaultdict(int)
    for pair in pair_projection:
        pair_by_classification[str(pair["classification"])] += 1

    return {
        "version": GRID_CORRESPONDENCE_VERSION,
        "value_independent_version": VALUE_INDEPENDENT_GRID_CORRESPONDENCE_VERSION,
        "correspondence_mode": correspondence_mode,
        "correspondence_contract_version": CORRESPONDENCE_CONTRACT_VERSION,
        "authority": GRID_CORRESPONDENCE_AUTHORITY,
        "read_only": True,
        "run_id": run_id,
        "grid_system_scope": "cross_page",
        "cross_page_identity": CROSS_PAGE_IDENTITY_SUPPORTED,
        "engine_versions": {
            "grid_correspondence": GRID_CORRESPONDENCE_VERSION,
            "value_independent_grid_correspondence": (
                VALUE_INDEPENDENT_GRID_CORRESPONDENCE_VERSION
            ),
            "correspondence_contract": CORRESPONDENCE_CONTRACT_VERSION,
            "grid_axis_classification": GRID_AXIS_CLASSIFICATION_VERSION,
            "dimension_annotation": DIMENSION_ANNOTATION_VERSION,
            "spatial_geometry": SPATIAL_GEOMETRY_VERSION,
            "index_rule": INDEX_RULE_VERSION,
            "schema": SCHEMA_VERSION,
        },
        "summary": {
            "pages": len(meta),
            "pages_with_confirmed_grid_systems": sum(
                1 for systems in systems_by_page.values() if systems
            ),
            "page_pairs_evaluated": len(pair_projection),
            "systems_evaluated": len(records),
            "by_classification": dict(sorted(by_classification.items())),
            "page_pairs_by_classification": dict(
                sorted(pair_by_classification.items())
            ),
            "confirmed_page_pairs": sum(
                1
                for pair in pair_projection
                if pair["classification"] == CORRESPONDENCE_CONFIRMED
            ),
            "confirmed_systems": by_classification.get(CORRESPONDENCE_CONFIRMED, 0),
            "value_independent_confirmed_page_pairs": sum(
                1
                for pair in pair_projection
                if pair["classification"]
                == CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT
            ),
            "value_independent_confirmed_systems": by_classification.get(
                CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT, 0
            ),
            "value_agreement_confirmed_systems": sum(
                1
                for record in records
                if is_confirmed_classification(record["classification"])
                and record.get("q12_value_agreement_corroborated")
            ),
            "value_different_confirmed_systems": sum(
                1
                for record in records
                if is_confirmed_classification(record["classification"])
                and record.get("value_differences")
            ),
            "visual_comparisons_created": 0,
            "visual_findings_created": 0,
            "subject_identities_created": 0,
            "review_decisions_created": 0,
        },
        "pages": {
            puid: {
                **meta[puid].to_public_dict(),
                "grid_systems": [
                    system.to_public_dict()
                    for _key, system in sorted(systems_by_page[puid].items())
                ],
            }
            for puid in sorted(meta)
        },
        "page_pairs": pair_projection,
        "systems": sorted(
            records,
            key=lambda item: (
                item["page_pair"],
                item["system"]["orientation"],
                item["system"]["edge"],
                item["system"]["family_key"],
            ),
        ),
        "note": (
            "Read-only cross-page grid-system correspondence. In "
            "value_independent mode the structural correspondence does not use "
            "the printed span values, so a consumer may compare those values via "
            "the existing comparator; the projection itself writes nothing. A "
            "confirmed correspondence is not engineering sign-off and is never a "
            "physical-instance identity."
        ),
    }


def _empty_system() -> _System:
    return _System(
        orientation="",
        edge="",
        family_key="",
        axes_by_label={},
        spans_by_pair={},
        labels=(),
        label_axes={},
        ambiguous_labels=set(),
        duplicate_span_pairs=set(),
    )


__all__ = [
    "GRID_CORRESPONDENCE_VERSION",
    "VALUE_INDEPENDENT_GRID_CORRESPONDENCE_VERSION",
    "GRID_CORRESPONDENCE_AUTHORITY",
    "EQUALITY_WITNESS_VERSION",
    "EQUALITY_WITNESS_NORMALIZATION",
    "CROSS_PAGE_IDENTITY_SUPPORTED",
    "GRID_CORRESPONDENCE_SPACING_TOLERANCE",
    "MIN_CORRESPONDENCE_SHARED_AXES",
    "MIN_CORRESPONDENCE_SHARED_SPANS",
    "CORRESPONDENCE_CONFIRMED",
    "CORRESPONDENCE_CONFIRMED_VALUE_INDEPENDENT",
    "CORRESPONDENCE_CANDIDATE",
    "AMBIGUOUS_OR_COMPETING",
    "INSUFFICIENT_EVIDENCE",
    "UNSUPPORTED",
    "CLASSIFICATIONS",
    "CONFIRMED_CLASSIFICATIONS",
    "CORRESPONDENCE_MODE_VALUE_AGREEMENT",
    "CORRESPONDENCE_MODE_VALUE_INDEPENDENT",
    "CORRESPONDENCE_MODES",
    "is_confirmed_classification",
    "RELATIONSHIP_SHARED_SECTION",
    "RELATIONSHIP_EXISTING_COMPARISON",
    "RELATIONSHIP_DRAWING_REFERENCE",
    "RELATIONSHIP_DRAWING_MENTION",
    "load_page_relationship_evidence",
    "build_grid_correspondence",
]
