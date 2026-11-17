"""CONSTRUCTION REVIEW-5: advisory OCR drawing-body documentary evidence.

Scope and authority
-------------------
This module reads *already persisted* local-OCR observations for one run and
projects cue-gated printed drawing-identifier candidates from drawing-body
regions (body tiles, notes, references, callouts). It is read-only: it writes
nothing to the database and creates no reference, relationship, identity,
finding, comparison or missing-drawing claim.

The OCR text is a source observation, not engineering authority. A candidate is
kept distinct from every existing authority tier:

1. OCR text detected on a page            -> this module (advisory candidate)
2. a candidate documentary reference      -> not admitted here
3. an independently qualified reference   -> existing native reference pipeline
4. a qualified drawing/view relationship  -> existing view-reference pipeline
5. a qualified engineering subject        -> existing dimension/subject pipeline
6. an admissible engineering comparison   -> existing comparator

A candidate that matches a printed identity of another sheet in the same run is
reported as *corroborated* by that independent identity; that corroborates the
target's existence in the imported set, never the reference or its meaning. A
candidate that matches nothing is a review lead, never a confirmed missing
drawing.

Why this exists
---------------
Whole-page/tiled OCR text is persisted in ``ocr_lines``/``ocr_regions`` with
engine/model/confidence/bbox provenance, but before CR5 no normal review
projection read it after indexing. Mixed and raster sheets therefore contributed
no documentary evidence to Results, reports or the assistant. This module makes
that evidence visible while keeping it strictly advisory.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
import unicodedata
from typing import Any, Mapping, Sequence

from .drawing_identity import (
    IDENTITY_AUTHORITY_NATIVE,
    IDENTITY_AUTHORITY_OCR,
)
from .ocr_evidence import OcrObservation
from .ocr_store import OcrStore, OcrStoreError
from .profiles import in_concrete_grade, norm_identifier
from .references import (
    _BODY_CODE_MAX_LEN,
    _BODY_CODE_PATTERNS,
    _body_code_followed_by_unit,
    _body_cue_before,
    _valid_body_code,
)

#: 1.1.0 (EV-15B-8J): the identity index is built from the identity guard's
#: effective view, so a rejected sheet number never corroborates a reference.
OCR_DOCUMENTARY_EVIDENCE_VERSION = "1.1.0"

#: The only authority string any candidate may carry.
AUTHORITY = "ocr_advisory_documentary_candidate"

#: A candidate is only produced from a completed OCR line at or above this
#: confidence. It is never lowered to increase a count.
MIN_CONFIDENCE = 0.80

#: Bounds keep the review contract and reports deterministic.
MAX_CANDIDATES = 400
MAX_CANDIDATES_PER_PAGE = 25
MAX_CONTEXT_CHARS = 240
MAX_MATCHED_PAGES = 5

#: Body/documentary roles. The title block is the page's own identity and
#: dimension regions are engineering evidence; neither is a body reference.
_DOCUMENTARY_ROLES = frozenset(
    {"body", "notes", "references", "callouts", "unknown", ""}
)

_CLASS_SELF = "self_reference"
_CLASS_CORROBORATED_NATIVE = "corroborated_imported_identity_native"
_CLASS_CORROBORATED_OCR = "corroborated_imported_identity_ocr"
_CLASS_CORROBORATED_FILENAME = "corroborated_imported_identity_filename"
_CLASS_AMBIGUOUS = "ambiguous_imported_identity"
_CLASS_NOT_PRESENT = "not_present_in_imported_set"
_CORROBORATED = (
    _CLASS_CORROBORATED_NATIVE,
    _CLASS_CORROBORATED_OCR,
    _CLASS_CORROBORATED_FILENAME,
)

_NOTE = (
    "OCR drawing-body candidates are advisory source observations. They are not "
    "admitted references, relationships, identities, engineering subjects or "
    "comparisons, and a code that does not match the imported set is not a "
    "confirmed missing drawing."
)

# OCR frequently misreads one character in an Icelandic cue. The tolerant cue
# is deliberately narrow: only a short, recognised cue stem within a bounded
# gap can qualify, and the candidate still needs a conservative sheet-code
# shape, a confidence floor and (for corroboration) an independent identity.
_CUE_STEMS = ("teikn", "telkn", "tekn", "drawing", "dwg", "sheet", "sja", "see", "refer", "sbr", "vis")
_CUE_FUZZY_MAX_GAP = 40


def _json_load(raw: Any) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(str(raw))
    except (TypeError, ValueError):
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _table_exists(db: Any, name: str) -> bool:
    try:
        row = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
    except Exception:
        return False
    return row is not None


def _fold(value: str) -> str:
    """Lower-case and strip diacritics for OCR-tolerant cue comparison."""

    decomposed = unicodedata.normalize("NFKD", value or "")
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (ca != cb),
                )
            )
        previous = current
    return previous[-1]


def _tolerant_cue_before(text: str, start: int) -> tuple[str, str] | None:
    """Find a near-miss OCR cue immediately before ``start``.

    Returns ``(cue_text, "ocr_tolerant")`` when a bounded OCR-tolerant cue
    precedes the code, otherwise ``None``. A strict cue match is handled by the
    canonical CR4 helper before this function is called. The tolerant path is
    deliberately narrow: one short cue stem (or a one-edit near miss of the
    Icelandic ``teikn``/``telkn`` stem) within a bounded gap, with no sentence
    boundary between the cue and the code.
    """

    window_start = max(0, start - _CUE_FUZZY_MAX_GAP)
    window = text[window_start:start]
    if not window.strip():
        return None
    if any(ch in window for ch in ";\n\r"):
        return None
    for match in reversed(list(re.finditer(r"[^\s]+", window))):
        raw_word = match.group(0)
        word = raw_word.strip(".,;:()[]{}")
        folded = _fold(word)
        letters = "".join(ch for ch in folded if ch.isalpha())
        if not letters:
            continue
        matched = any(letters.startswith(stem) for stem in _CUE_STEMS)
        if not matched and len(letters) >= 4:
            head = letters[:6]
            matched = any(
                _levenshtein(head, stem) <= 1 for stem in ("teikn", "telkn")
            )
        if not matched:
            continue
        cue_end = window_start + match.end()
        between = text[cue_end:start]
        # An abbreviation period immediately after the cue is allowed; any
        # other sentence terminator means this code belongs to a new sentence.
        if between.startswith("."):
            between = between[1:]
        if any(ch in between for ch in ".;\n\r"):
            return None
        return raw_word, "ocr_tolerant"
    return None


def _cue_before(text: str, start: int) -> tuple[str, str] | None:
    strict = _body_cue_before(text, start)
    if strict is not None:
        return strict.group(0), "explicit"
    tolerant = _tolerant_cue_before(text, start)
    if tolerant is not None:
        return tolerant
    return None


def _identity_index(db: Any, run_id: str) -> dict[str, dict[str, Any]]:
    """Map normalized printed identifiers to their pages and authority.

    Only printed title-block identifiers (or a full identifier that is not just
    the filename) participate. Filename-only identities are never corroboration
    for a printed sheet code.
    """

    index: dict[str, dict[str, Any]] = {}
    if not _table_exists(db, "drawing_identities"):
        return index
    from .identity_guard import effective_identity_rows

    # EV-15B-8J: the guard's effective view. A sheet number the guard rejected
    # is not a corroborating printed identity (it reads like a page with no
    # number, so it never corroborates a reference by itself).
    rows = effective_identity_rows(db.conn, run_id)
    for row in rows:
        page_uid = str(row["page_uid"] or "")
        full = str(row["full_identifier"] or "").strip()
        filename = str(row["filename_identifier"] or "").strip()
        titleblock = str(row["titleblock_identifier"] or "").strip()
        printed = titleblock or (full if full and full != filename else "")
        if not printed:
            continue
        normalized = norm_identifier(printed)
        if not normalized:
            continue
        evidence = _json_load(row["evidence_json"])
        authority = str(evidence.get("identifier_authority") or "").strip()
        source = str(row["identifier_source"] or "").strip()
        # Authority, not the storage source, decides the tier. An OCR-supported
        # title-block identity also stores identifier_source="titleblock"; it
        # must not be presented as a native identity.
        if authority == IDENTITY_AUTHORITY_NATIVE:
            kind = "native"
        elif authority == IDENTITY_AUTHORITY_OCR or evidence.get("ocr_only_titleblock_identity"):
            kind = "ocr"
        elif source.startswith("titleblock"):
            kind = "native"
        else:
            kind = "filename"
        entry = index.setdefault(
            normalized,
            {"pages": set(), "authorities": set(), "printed": set()},
        )
        if page_uid:
            entry["pages"].add(page_uid)
        entry["authorities"].add(kind)
        entry["printed"].add(printed)
    return index


def _classify(
    normalized: str,
    page_uid: str,
    identities: Mapping[str, dict[str, Any]],
) -> tuple[str, list[str], list[str]]:
    entry = identities.get(normalized)
    if not entry:
        return _CLASS_NOT_PRESENT, [], []
    pages = sorted(str(p) for p in entry["pages"] if p)
    authorities = sorted(str(a) for a in entry["authorities"])
    if page_uid and page_uid in entry["pages"]:
        return _CLASS_SELF, pages[:MAX_MATCHED_PAGES], authorities
    if len(pages) > 1:
        return _CLASS_AMBIGUOUS, pages[:MAX_MATCHED_PAGES], authorities
    if "native" in authorities:
        return _CLASS_CORROBORATED_NATIVE, pages[:MAX_MATCHED_PAGES], authorities
    if "ocr" in authorities:
        return _CLASS_CORROBORATED_OCR, pages[:MAX_MATCHED_PAGES], authorities
    return _CLASS_CORROBORATED_FILENAME, pages[:MAX_MATCHED_PAGES], authorities


def _latest_pass_rows(db: Any, run_id: str) -> tuple[str, list[Any]]:
    """Return ``(pass_id, completeness_rows)`` for the latest coverage pass."""

    if not _table_exists(db, "analysis_run_passes"):
        return "", []
    if not _table_exists(db, "analysis_run_pass_completeness"):
        return "", []
    row = db.conn.execute(
        "SELECT pass_id FROM analysis_run_passes WHERE analysis_run_id = ? "
        "ORDER BY started_at DESC, rowid DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    if row is None:
        return "", []
    pass_id = str(row["pass_id"] or "")
    if not pass_id:
        return "", []
    rows = db.conn.execute(
        "SELECT page_uid, generation_id, regions_completed, ocr_complete, "
        "regions_total FROM analysis_run_pass_completeness "
        "WHERE analysis_run_id = ? AND pass_id = ?",
        (run_id, pass_id),
    ).fetchall()
    return pass_id, list(rows)


def _scoped_observations(
    db: Any, run_id: str
) -> tuple[list[OcrObservation], dict[str, Any]]:
    """Read current-generation OCR observations for the run.

    Returns the observations and a scope record. Superseded generations are
    never read: observations are fetched per page with the generation id that
    the current coverage pass recorded. When no current pass exists the result
    is empty and explicitly limited, not a silent unscoped query.
    """

    pass_id, rows = _latest_pass_rows(db, run_id)
    scope: dict[str, Any] = {
        "pass_id": pass_id or None,
        "generation_scoped": True,
        "pages_with_current_generation": 0,
    }
    if not rows:
        scope["status"] = "no_current_pass"
        return [], scope
    store = OcrStore(db)
    observations: list[OcrObservation] = []
    for row in rows:
        generation_id = str(row["generation_id"] or "")
        if not generation_id:
            continue
        try:
            regions_completed = int(row["regions_completed"] or 0)
        except Exception:
            regions_completed = 0
        if regions_completed <= 0:
            continue
        page_uid = str(row["page_uid"] or "")
        if not page_uid:
            continue
        scope["pages_with_current_generation"] += 1
        try:
            found = store.get_observations(
                page_uid=page_uid, generation_id=generation_id
            )
        except OcrStoreError:
            continue
        observations.extend(found)
    scope["status"] = "current_pass"
    return observations, scope


def build_ocr_documentary_evidence(
    db: Any,
    run_id: str,
    *,
    include_candidates: bool = True,
) -> dict[str, Any]:
    """Build the advisory OCR documentary evidence projection for one run.

    The result is deterministic for a fixed database state. It is safe to call
    when OCR was never enabled or the database predates the OCR schema: it then
    returns an explicit empty/limited projection.
    """

    base: dict[str, Any] = {
        "version": OCR_DOCUMENTARY_EVIDENCE_VERSION,
        "authority": AUTHORITY,
        "admission": "not_admitted",
        "creates_reference": False,
        "creates_finding": False,
        "creates_relationship": False,
        "comparison_admitted": False,
        "min_confidence": MIN_CONFIDENCE,
        "note": _NOTE,
    }
    if not (_table_exists(db, "ocr_lines") and _table_exists(db, "ocr_regions")):
        base["status"] = "ocr_not_available"
        base["summary"] = _empty_summary()
        base["candidates"] = []
        base["limitations"] = [
            "no OCR evidence tables exist for this run; OCR documentary evidence was not evaluated"
        ]
        return base

    observations, scope = _scoped_observations(db, run_id)
    identities = _identity_index(db, run_id)

    candidates: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()
    per_page: dict[str, int] = {}
    pages_with_body_text: set[str] = set()
    observations_inspected = 0
    truncated = False

    for observation in observations:
        role = str(observation.role or "").strip().lower()
        if role not in _DOCUMENTARY_ROLES:
            continue
        observations_inspected += 1
        text = observation.raw_text or observation.normalized_text or ""
        if not text.strip():
            continue
        page_uid = str(observation.page_uid or "")
        pages_with_body_text.add(page_uid)
        try:
            confidence = float(observation.confidence or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0
        if confidence < MIN_CONFIDENCE:
            continue
        if per_page.get(page_uid, 0) >= MAX_CANDIDATES_PER_PAGE:
            truncated = True
            continue
        line_codes: set[tuple[int, int, str]] = set()
        for _grammar, pattern in _BODY_CODE_PATTERNS:
            for match in pattern.finditer(text):
                raw = (match.group("id") or "").strip()
                if len(raw) > _BODY_CODE_MAX_LEN:
                    continue
                if not _valid_body_code(raw):
                    continue
                start, end = match.start("id"), match.end("id")
                cue = _cue_before(text, start)
                if cue is None:
                    continue
                if in_concrete_grade(text, start, end):
                    continue
                if _body_code_followed_by_unit(text, end):
                    continue
                normalized = norm_identifier(raw)
                if not normalized:
                    continue
                dedupe = (start, end, normalized)
                if dedupe in line_codes:
                    continue
                line_codes.add(dedupe)
                classification, matched_pages, matched_authorities = _classify(
                    normalized, page_uid, identities
                )
                key = (page_uid, normalized, classification)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                bbox = list(observation.bbox or (0.0, 0.0, 0.0, 0.0))
                candidates.append(
                    {
                        "page_uid": page_uid,
                        "page_index": observation.page_index,
                        "region_key": observation.region_key,
                        "region_id": observation.region_id,
                        "role": role,
                        "observation_id": observation.observation_id,
                        "bbox": [round(float(v), 2) for v in bbox],
                        "confidence": round(confidence, 4),
                        "source_file_sha256": observation.source_file_sha256,
                        "engine": observation.engine,
                        "engine_version": observation.engine_version,
                        "model_id": observation.model_id,
                        "model_sha256": observation.model_sha256,
                        "manifest_id": observation.manifest_id,
                        "preprocessing": observation.preprocessing,
                        "preprocessing_version": observation.preprocessing_version,
                        "orientation": observation.orientation,
                        "printed_code": raw,
                        "normalized_code": normalized,
                        "cue_text": cue[0],
                        "cue_kind": cue[1],
                        "classification": classification,
                        "matched_page_uids": matched_pages,
                        "matched_authorities": matched_authorities,
                        "authority": AUTHORITY,
                        "admission": "not_admitted",
                        "creates_reference": False,
                        "creates_finding": False,
                        "creates_relationship": False,
                        "comparison_admitted": False,
                        "context_text": text.strip()[:MAX_CONTEXT_CHARS],
                    }
                )
                per_page[page_uid] = per_page.get(page_uid, 0) + 1
                if len(candidates) >= MAX_CANDIDATES:
                    truncated = True
                    break
            if len(candidates) >= MAX_CANDIDATES or per_page.get(page_uid, 0) >= MAX_CANDIDATES_PER_PAGE:
                break

    candidates.sort(
        key=lambda c: (
            str(c["page_uid"]),
            -float(c["confidence"]),
            str(c["normalized_code"]),
            str(c["classification"]),
        )
    )
    summary = _summarise(
        candidates,
        pages_with_body_text=pages_with_body_text,
        observations_inspected=observations_inspected,
        truncated=truncated,
        scope=scope,
    )
    base["status"] = "evaluated" if scope.get("status") == "current_pass" else "not_evaluated"
    base["scope"] = scope
    base["summary"] = summary
    if include_candidates:
        base["candidates"] = candidates
    else:
        base["candidates"] = []
    base["limitations"] = _limitations(summary, scope, truncated)
    return base


def _empty_summary() -> dict[str, Any]:
    return {
        "observations_inspected": 0,
        "pages_with_body_text": 0,
        "pages_with_candidates": 0,
        "candidates_total": 0,
        "by_classification": {},
        "by_cue_kind": {},
        "by_role": {},
        "corroborated_total": 0,
        "corroborated_native": 0,
        "corroborated_ocr": 0,
        "not_present_total": 0,
        "self_reference_total": 0,
        "confidence_min": None,
        "confidence_median": None,
        "engine_versions": [],
        "truncated": False,
    }


def _summarise(
    candidates: Sequence[Mapping[str, Any]],
    *,
    pages_with_body_text: set[str],
    observations_inspected: int,
    truncated: bool,
    scope: Mapping[str, Any],
) -> dict[str, Any]:
    by_class: dict[str, int] = {}
    by_cue: dict[str, int] = {}
    by_role: dict[str, int] = {}
    pages: set[str] = set()
    confidences: list[float] = []
    engine_versions: set[str] = set()
    for candidate in candidates:
        classification = str(candidate.get("classification") or "")
        by_class[classification] = by_class.get(classification, 0) + 1
        cue_kind = str(candidate.get("cue_kind") or "")
        by_cue[cue_kind] = by_cue.get(cue_kind, 0) + 1
        role = str(candidate.get("role") or "")
        by_role[role] = by_role.get(role, 0) + 1
        pages.add(str(candidate.get("page_uid") or ""))
        try:
            confidences.append(float(candidate.get("confidence") or 0.0))
        except (TypeError, ValueError):
            pass
        engine_versions.add(str(candidate.get("engine_version") or ""))
    corroborated_native = by_class.get(_CLASS_CORROBORATED_NATIVE, 0)
    corroborated_ocr = by_class.get(_CLASS_CORROBORATED_OCR, 0)
    corroborated_filename = by_class.get(_CLASS_CORROBORATED_FILENAME, 0)
    summary = _empty_summary()
    summary.update(
        {
            "observations_inspected": int(observations_inspected),
            "pages_with_body_text": len(pages_with_body_text),
            "pages_with_candidates": len(pages),
            "candidates_total": len(candidates),
            "by_classification": dict(sorted(by_class.items())),
            "by_cue_kind": dict(sorted(by_cue.items())),
            "by_role": dict(sorted(by_role.items())),
            "corroborated_total": corroborated_native
            + corroborated_ocr
            + corroborated_filename,
            "corroborated_native": corroborated_native,
            "corroborated_ocr": corroborated_ocr,
            "not_present_total": by_class.get(_CLASS_NOT_PRESENT, 0),
            "self_reference_total": by_class.get(_CLASS_SELF, 0),
            "confidence_min": round(min(confidences), 4) if confidences else None,
            "confidence_median": (
                round(float(statistics.median(confidences)), 4)
                if confidences
                else None
            ),
            "engine_versions": sorted(v for v in engine_versions if v),
            "truncated": bool(truncated),
            "scope_status": str(scope.get("status") or ""),
        }
    )
    return summary


def _limitations(
    summary: Mapping[str, Any],
    scope: Mapping[str, Any],
    truncated: bool,
) -> list[str]:
    limitations: list[str] = []
    if scope.get("status") != "current_pass":
        limitations.append(
            "no current OCR coverage pass was found for this run; OCR drawing-body "
            "documentary evidence was not evaluated"
        )
        return limitations
    total = int(summary.get("candidates_total") or 0)
    if total:
        limitations.append(
            f"{total} OCR-only drawing-body documentary candidate(s) were observed "
            "on "
            f"{int(summary.get('pages_with_candidates') or 0)} page(s); they are "
            "advisory and create no reference, relationship, finding or "
            "missing-drawing claim"
        )
    not_present = int(summary.get("not_present_total") or 0)
    if not_present:
        limitations.append(
            f"{not_present} OCR-observed printed code(s) do not match a printed "
            "identity in this run; they may be detail/room labels, external "
            "documents or OCR misreads and are NOT reported as missing drawings"
        )
    if truncated:
        limitations.append(
            "the OCR documentary candidate list was bounded; additional candidates "
            "may exist beyond the reported limit"
        )
    return limitations


def summarise_for_coverage(db: Any, run_id: str) -> dict[str, Any]:
    """Small, stable summary for the coverage model (no candidate list)."""

    projection = build_ocr_documentary_evidence(db, run_id, include_candidates=False)
    summary = dict(projection.get("summary") or _empty_summary())
    summary["version"] = OCR_DOCUMENTARY_EVIDENCE_VERSION
    summary["authority"] = AUTHORITY
    summary["admission"] = "not_admitted"
    summary["limitations"] = list(projection.get("limitations") or ())
    summary["status"] = projection.get("status")
    return summary


def evidence_digest(db: Any, run_id: str) -> str:
    """Deterministic digest of the advisory candidate identities (for audits)."""

    projection = build_ocr_documentary_evidence(db, run_id, include_candidates=True)
    identity_pairs = [
        [c.get("page_uid"), c.get("normalized_code"), c.get("classification")]
        for c in projection.get("candidates") or []
    ]
    payload = json.dumps(identity_pairs, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


__all__ = [
    "AUTHORITY",
    "OCR_DOCUMENTARY_EVIDENCE_VERSION",
    "build_ocr_documentary_evidence",
    "evidence_digest",
    "summarise_for_coverage",
]
