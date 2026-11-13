"""CONSTRUCTION REVIEW-6: qualify repeat-observed OCR documentary references.

Scope and authority
-------------------
This module is a narrow qualification layer over the CR5 advisory projection
(:mod:`bim_engine.ocr_documentary_evidence`). It does not recognise text, run an
OCR engine or write evidence. It answers one question:

    when does an OCR-observed printed drawing reference on a raster sheet have
    enough independent support to become a reviewer-confirmable documentary
    reference?

It deliberately does **not** answer the engineering question. A qualified
reference is:

* still an OCR-tier observation, never native authority;
* a navigation/documentary relationship claim only at the "qualified for
  reviewer confirmation" stage, never a graph relationship or a comparison;
* never a confirmed missing drawing, a physical-instance identity or an
  engineering defect.

The authority ladder is preserved exactly:

1. OCR text on a page                       -> CR5 advisory candidate
2. a candidate documentary reference         -> CR5 (advisory only)
3. a qualified documentary reference         -> this module (reviewer-confirmable)
4. a resolved documentary target             -> existing reference/reconcile graph
5. a qualified view relationship             -> existing view-reference pipeline
6. a qualified engineering subject           -> existing dimension/subject pipeline
7. an admissible engineering comparison      -> existing comparator

Qualification rules (all must hold)
-----------------------------------
* The observation is a completed current-generation OCR line from a documentary
  body role, carries an explicit reference cue and has confidence >= 0.90.
  The lower CR5 advisories remain visible but are not qualified.
* The same normalized printed code is observed on at least two **distinct source
  pages**. Repeated lines on one page are not independent support.
* All observations agree on one unique imported target page. An ambiguous,
  competing or missing target is refused, never chosen by nearest match.
* The target's printed identity authority is native or OCR-supported. A
  filename-only identity is not corroboration.
* The target is not one of the source pages (a self reference is not a
  cross-page documentary relationship).
* For a not-present code there is no independent evidence that distinguishes an
  omitted drawing from a legitimate external document, an OCR misread or a
  separately delivered package. Such a code stays advisory and is not qualified
  in this slice. This is intentional and is recorded as a refusal reason.

Two observations from the same OCR recognition pass are not treated as
independent *native* corroboration. The qualification basis is explicitly
"repeat OCR observation", and the target identity tier is reported separately so
a consumer can never present an OCR-supported target as native.
"""

from __future__ import annotations

import hashlib
from typing import Any, Mapping, Sequence

from .constants import PAGE_ALTERNATIVE_REQUIRED
from .ocr_documentary_evidence import build_ocr_documentary_evidence
from .profiles import norm_identifier

OCR_DOCUMENTARY_QUALIFICATION_VERSION = "1.2.0"

#: The only authority string a qualified entry may carry.
AUTHORITY = "ocr_documentary_qualified_reference"

#: EV-9A-F: the single truthful coverage line when the OCR documentary check
#: has raster pages to examine but no OCR evidence was examined. It is carried
#: by the coverage summary and the report data so Results and both PDFs can
#: render it without matching on translated text.
R_D2_COULD_NOT_CHECK_LIMITATION = (
    "OCR-tilvísanir í meginmáli (R-D2) voru ekki metnar: engar "
    "OCR-athuganir á teikningum lágu fyrir í þessari keyrslu. Því er "
    "ekki hægt að fullyrða að slíkar tilvísanir vanti eða samræmist; "
    "niðurstaðan er ekki hrein niðurstaða fyrir þann þátt."
)

#: Qualification is stricter than the CR5 advisory floor (0.80). Confidence is
#: supporting evidence, never the qualification itself.
QUALIFY_MIN_CONFIDENCE = 0.90

#: Two distinct source pages are required. Two lines on one page are one
#: recognition context, not independent documentary support.
QUALIFY_MIN_DISTINCT_PAGES = 2

_MAX_OBSERVATIONS = 12
_MAX_QUALIFIED = 100

_CLASS_CORROBORATED_NATIVE = "corroborated_imported_identity_native"
_CLASS_CORROBORATED_OCR = "corroborated_imported_identity_ocr"
_CLASS_CORROBORATED_FILENAME = "corroborated_imported_identity_filename"
_CLASS_AMBIGUOUS = "ambiguous_imported_identity"
_CLASS_SELF = "self_reference"
_CLASS_NOT_PRESENT = "not_present_in_imported_set"
_QUALIFIABLE_CLASSES = (
    _CLASS_CORROBORATED_NATIVE,
    _CLASS_CORROBORATED_OCR,
)

_NOTE = (
    "A qualified OCR documentary reference is repeat-observed OCR evidence that "
    "has been matched to one imported target. It is not native authority, not a "
    "graph relationship, not a comparison and not a confirmed defect. A reviewer "
    "must confirm the printed reference before it is treated as coordination "
    "evidence."
)

_REFUSAL_SINGLE_PAGE = "single_page_observation"
_REFUSAL_LOW_CONFIDENCE = "confidence_below_qualification_floor"
_REFUSAL_IMPLICIT_CUE = "implicit_or_tolerant_cue"
_REFUSAL_NOT_PRESENT = "not_present_target_not_qualified"
_REFUSAL_AMBIGUOUS = "ambiguous_or_competing_target"
_REFUSAL_FILENAME = "filename_only_target_authority"
_REFUSAL_SELF = "only_self_reference"
_REFUSAL_INCONSISTENT = "inconsistent_target_set"


def _stable_key(prefix: str, *parts: str) -> str:
    payload = "\x1f".join(str(p) for p in parts)
    return prefix + hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32].upper()


def _as_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _target_authority(authorities: Sequence[str]) -> str | None:
    values = {str(a) for a in authorities}
    if "native" in values:
        return "native"
    if "ocr" in values:
        return "ocr"
    return None


def _observation(entry: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "page_uid": str(entry.get("page_uid") or ""),
        "page_index": entry.get("page_index"),
        "region_key": entry.get("region_key"),
        "role": str(entry.get("role") or ""),
        "bbox": list(entry.get("bbox") or (0.0, 0.0, 0.0, 0.0)),
        "confidence": round(_as_float(entry.get("confidence")), 4),
        "printed_code": str(entry.get("printed_code") or ""),
        "normalized_code": str(entry.get("normalized_code") or ""),
        "cue_text": str(entry.get("cue_text") or ""),
        "cue_kind": str(entry.get("cue_kind") or ""),
        "classification": str(entry.get("classification") or ""),
        "source_file_sha256": entry.get("source_file_sha256"),
        "engine": entry.get("engine"),
        "engine_version": entry.get("engine_version"),
        "model_id": entry.get("model_id"),
        "model_sha256": entry.get("model_sha256"),
        "context_text": str(entry.get("context_text") or "")[:160],
    }


def _empty(status: str) -> dict[str, Any]:
    return {
        "version": OCR_DOCUMENTARY_QUALIFICATION_VERSION,
        "authority": AUTHORITY,
        "admission": "qualified_for_reviewer_confirmation",
        "creates_reference": False,
        "creates_relationship": False,
        "creates_finding": False,
        "comparison_admitted": False,
        "qualified": [],
        "not_qualified": [],
        "status": status,
        "note": _NOTE,
        "limitations": [],
    }


def build_ocr_documentary_qualification(
    db: Any, run_id: str
) -> dict[str, Any]:
    """Return qualified and refused repeat-observed OCR documentary references.

    The result is deterministic for a fixed database state and read-only. It is
    safe on runs without OCR evidence: the projection reports the explicit
    not-available/not-evaluated status.
    """

    projection = build_ocr_documentary_evidence(db, run_id, include_candidates=True)
    status = str(projection.get("status") or "")
    if status != "evaluated":
        result = _empty(status or "not_evaluated")
        result["limitations"] = list(projection.get("limitations") or ())
        return result

    candidates = list(projection.get("candidates") or [])
    grouped: dict[str, list[dict[str, Any]]] = {}
    for candidate in candidates:
        code = norm_identifier(str(candidate.get("normalized_code") or ""))
        if not code:
            continue
        grouped.setdefault(code, []).append(candidate)

    qualified: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []
    for code in sorted(grouped):
        entries = grouped[code]
        outcome = _qualify_group(code, entries)
        if "reason" in outcome:
            refused.append(outcome)
        else:
            qualified.append(outcome)
        if len(qualified) >= _MAX_QUALIFIED:
            break

    result = _empty("evaluated")
    result["qualified"] = qualified
    result["not_qualified"] = refused
    result["summary"] = {
        "candidate_codes": len(grouped),
        "qualified_total": len(qualified),
        "not_qualified_total": len(refused),
        "qualified_observations": sum(
            int(item.get("observation_count") or 0) for item in qualified
        ),
        "by_refusal_reason": _count_reasons(refused),
    }
    limitations: list[str] = []
    if qualified:
        limitations.append(
            f"{len(qualified)} OCR documentary reference(s) met the repeat-observation "
            "qualification and are exposed as reviewer-confirmation items only; "
            "they are not native references, graph relationships, comparisons or "
            "confirmed defects"
        )
    if refused:
        limitations.append(
            f"{len(refused)} OCR documentary code(s) did not meet the qualification "
            "floor and remain advisory; a not-present target is not qualified as a "
            "missing drawing in this slice"
        )
    result["limitations"] = limitations
    return result


def _count_reasons(refused: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in refused:
        reason = str(item.get("reason") or "")
        counts[reason] = counts.get(reason, 0) + 1
    return dict(sorted(counts.items()))


def _qualify_group(
    code: str, entries: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """Return a qualified entry, or a refusal record explaining why not."""

    base = {
        "normalized_code": code,
        "printed_code": str(
            max(entries, key=lambda e: _as_float(e.get("confidence"))).get(
                "printed_code"
            )
            or code
        ),
        "authority": AUTHORITY,
        "admission": "qualified_for_reviewer_confirmation",
        "creates_reference": False,
        "creates_relationship": False,
        "creates_finding": False,
        "comparison_admitted": False,
    }

    explicit = [
        e
        for e in entries
        if str(e.get("cue_kind") or "") == "explicit"
        and _as_float(e.get("confidence")) >= QUALIFY_MIN_CONFIDENCE
        and str(e.get("classification") or "") != _CLASS_SELF
    ]
    if not explicit:
        return {
            **base,
            "reason": _REFUSAL_IMPLICIT_CUE
            if any(str(e.get("cue_kind") or "") != "explicit" for e in entries)
            else _REFUSAL_LOW_CONFIDENCE,
            "observation_count": len(entries),
            "distinct_pages": len({str(e.get("page_uid")) for e in entries}),
        }

    classes = {str(e.get("classification") or "") for e in explicit}
    if _CLASS_NOT_PRESENT in classes:
        return {
            **base,
            "reason": _REFUSAL_NOT_PRESENT,
            "observation_count": len(explicit),
            "distinct_pages": len({str(e.get("page_uid")) for e in explicit}),
        }
    if _CLASS_AMBIGUOUS in classes:
        return {
            **base,
            "reason": _REFUSAL_AMBIGUOUS,
            "observation_count": len(explicit),
            "distinct_pages": len({str(e.get("page_uid")) for e in explicit}),
        }
    if not classes.issubset(set(_QUALIFIABLE_CLASSES)):
        return {
            **base,
            "reason": _REFUSAL_FILENAME,
            "observation_count": len(explicit),
            "distinct_pages": len({str(e.get("page_uid")) for e in explicit}),
        }

    target_sets = {
        frozenset(str(p) for p in (e.get("matched_page_uids") or []) if p)
        for e in explicit
    }
    if len(target_sets) != 1:
        return {
            **base,
            "reason": _REFUSAL_INCONSISTENT,
            "observation_count": len(explicit),
            "distinct_pages": len({str(e.get("page_uid")) for e in explicit}),
        }
    target_pages = sorted(next(iter(target_sets)))
    if len(target_pages) != 1:
        return {
            **base,
            "reason": _REFUSAL_AMBIGUOUS,
            "observation_count": len(explicit),
            "distinct_pages": len({str(e.get("page_uid")) for e in explicit}),
        }
    target_page = target_pages[0]

    source_pages = {str(e.get("page_uid") or "") for e in explicit if e.get("page_uid")}
    if not source_pages or target_page in source_pages:
        return {
            **base,
            "reason": _REFUSAL_SELF,
            "observation_count": len(explicit),
            "distinct_pages": len(source_pages),
        }
    if len(source_pages) < QUALIFY_MIN_DISTINCT_PAGES:
        return {
            **base,
            "reason": _REFUSAL_SINGLE_PAGE,
            "observation_count": len(explicit),
            "distinct_pages": len(source_pages),
        }

    authorities: list[str] = []
    for entry in explicit:
        authorities.extend(str(a) for a in (entry.get("matched_authorities") or []))
    target_authority = _target_authority(authorities)
    if target_authority is None:
        return {
            **base,
            "reason": _REFUSAL_FILENAME,
            "observation_count": len(explicit),
            "distinct_pages": len(source_pages),
        }

    observations = sorted(
        (_observation(e) for e in explicit),
        key=lambda o: (str(o.get("page_uid")), -float(o.get("confidence") or 0.0)),
    )[:_MAX_OBSERVATIONS]
    classification = (
        _CLASS_CORROBORATED_NATIVE
        if target_authority == "native"
        else _CLASS_CORROBORATED_OCR
    )
    return {
        **base,
        "qualified_id": _stable_key("ocrq-", code, target_page),
        "classification": classification,
        "target_page_uid": target_page,
        "target_identity_authority": target_authority,
        "observation_count": len(explicit),
        "source_page_uids": sorted(source_pages),
        "distinct_source_pages": len(source_pages),
        "observations": observations,
        "qualification_basis": [
            "explicit_reference_cue",
            f"confidence_at_least_{QUALIFY_MIN_CONFIDENCE:.2f}",
            f"repeat_observations_on_{len(source_pages)}_distinct_pages",
            "unique_imported_target",
            f"target_identity_authority_{target_authority}",
        ],
        "review_action": "confirm_printed_reference",
        "limitations": [
            "the printed reference and target identity are OCR-tier evidence; the "
            "target identity is not native unless target_identity_authority says so",
            "a reviewer must confirm the printed reference before it is used as "
            "documentary coordination",
            "this qualification never creates an engineering comparison or a "
            "confirmed defect",
        ],
    }


def run_has_raster_pages(db: Any, run_id: str) -> bool:
    """True when the run contains a page that required a raster/OCR read.

    ``requires_alternative`` and ``alternative_required`` are the persisted
    markers the extraction pipeline sets for a page it could not read natively.
    A run with none of them has nothing for the OCR documentary check to
    examine, so "could not check" would be noise rather than coverage truth.
    """

    try:
        row = db.conn.execute(
            """
            SELECT 1
            FROM run_pages rp
            JOIN pages p ON p.page_uid = rp.page_uid
            WHERE rp.run_id = ?
              AND (p.requires_alternative = 1 OR p.extraction_status = ?)
            LIMIT 1
            """,
            (run_id, PAGE_ALTERNATIVE_REQUIRED),
        ).fetchone()
    except Exception:
        return False
    return row is not None


def summarise_for_coverage(db: Any, run_id: str) -> dict[str, Any]:
    """Small, stable summary for coverage/contract projections."""

    projection = build_ocr_documentary_qualification(db, run_id)
    summary = dict(projection.get("summary") or {})
    summary["version"] = OCR_DOCUMENTARY_QUALIFICATION_VERSION
    summary["authority"] = AUTHORITY
    summary["admission"] = "qualified_for_reviewer_confirmation"
    summary["status"] = projection.get("status")
    summary["limitations"] = list(projection.get("limitations") or ())
    # EV-9A-F: an evaluated projection with no documentary candidate examined
    # nothing. It is "could not check" only when the run actually has raster
    # pages whose evidence would need OCR; a native-only run has nothing to
    # examine, so the state is "not_applicable" and no limitation is emitted.
    examined = int(summary.get("candidate_codes") or 0)
    if projection.get("status") == "evaluated" and examined == 0:
        if run_has_raster_pages(db, run_id):
            summary["state"] = "could_not_check"
            summary["examined_nothing"] = True
            summary["limitation"] = R_D2_COULD_NOT_CHECK_LIMITATION
        else:
            summary["state"] = "not_applicable"
            summary["examined_nothing"] = False
            summary["reason"] = "no_scanned_pages"
    else:
        summary["state"] = (
            "evaluated"
            if projection.get("status") == "evaluated"
            else "not_evaluated"
        )
        summary["examined_nothing"] = False
    return summary


__all__ = [
    "AUTHORITY",
    "OCR_DOCUMENTARY_QUALIFICATION_VERSION",
    "QUALIFY_MIN_CONFIDENCE",
    "QUALIFY_MIN_DISTINCT_PAGES",
    "R_D2_COULD_NOT_CHECK_LIMITATION",
    "build_ocr_documentary_qualification",
    "run_has_raster_pages",
    "summarise_for_coverage",
]
