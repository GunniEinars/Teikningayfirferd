"""CONSTRUCTION REVIEW-30 / CR31 — cross-drawing level consistency (R-J6).

This is a bounded, existing-first engineering coordination workflow.  It reads
only persisted native text evidence and compares the explicit ``GK`` (finished
floor level) elevations printed on drawings of one project, one drawing
set/series.

Why the level *rank* is the correspondence (not an independently identified
storey)
--------------------------------------------------------------------------
A printed ``GK +40,27`` value cannot identify a storey by itself: a drawing may
legitimately show only a subset of levels, and several ``GK`` levels exist in one
building.  The rule therefore establishes correspondence by the **ascending rank
of the distinct GK levels in the page's level set**, not by exact numeric
equality.  That is a *numerical rank correlation*; it is **not** an independently
identified storey, a geometrically identified level or a physical-instance
identity.  The printed value ordering is used to assign the rank, so the rule
must not claim that printed values are unused for correspondence.

To avoid false associations the alignment must be corroborated:

* both pages must carry a resolved **native printed project number** and it must
  be the **same project**; two unrelated projects that share a series number can
  never be compared (CR31 correction);
* both pages must carry at least three distinct ``GK`` levels;
* both sets must have the same number of levels;
* every level except at most one must agree within a small drafting tolerance;
* the lowest (datum) level must agree.

Only then is the single differing rank treated as a candidate discrepancy.  Two
or more differences mean the sets may describe different storey subsets and the
pair is refused, never compared.  A bounded compatible-subgroup pass may still
compare two pages that are compatible with each other even when neither matches
the group's modal reference; it never compares all pairs.

The result is **type-level cross-drawing coordination evidence**: an advisory
inquiry, not a confirmed design defect, not a revision chronology and not a
physical-instance identity.  The module never parses a PDF, calls a model, writes
an index row or creates a second comparison pipeline.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Mapping

from .constants import (
    CAT_LEVEL_CONSISTENCY,
    CONF_STRONG,
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_NOT_APPLICABLE,
    SEV_INQUIRY,
)
from .findings import EvidenceRef, Rule, RuleContext, RuleResult, make_candidate
from .index_store import stable_hash
from .profiles import norm_identifier

LEVEL_CONSISTENCY_VERSION = "1.1.0"
LEVEL_CONSISTENCY_RULE_ID = "R-J6"
LEVEL_CONSISTENCY_CATEGORY = CAT_LEVEL_CONSISTENCY

#: Authority of every emitted comparison/inquiry. It is type-level cross-drawing
#: coordination evidence, never an engineering sign-off and never a
#: physical-instance identity.
LEVEL_CONSISTENCY_AUTHORITY = "advisory_type_level_cross_drawing_level_coordination"

#: CR31 identity honesty.  The rule only ever establishes a numerical rank
#: correlation with corroborating levels.  These tiers are recorded explicitly so
#: no consumer can present the result as an independent storey identity.
IDENTITY_TIER_RANK_CORRELATED = "numerically_rank_correlated_level"
IDENTITY_TIER_CORROBORATED_UNPROVEN = "corroborated_but_unproven_correspondence"
IDENTITY_METHOD = "ascending_gk_level_rank_with_corroborating_levels"

#: Bounded compatible-subgroup recovery.  Two pages may be mutually compatible
#: even when neither matches the modal reference.  The pass compares distinct
#: signatures (not all page pairs) and is capped so it can never become an
#: unbounded all-pairs match.
MAX_COMPATIBLE_SUBGROUP_SIGNATURES = 16
MAX_COMPATIBLE_SUBGROUP_COMPARISONS = 8

#: One explicit finished-floor level marker: ``GK +40,27``, ``GK 35,25``,
#: ``GK+44.25``.  The value is always metres with two or three decimals.
_LEVEL_RE = re.compile(
    r"\bGK\s*\+?\s*(-?\d{1,3})[.,](\d{2,3})\b",
    re.IGNORECASE,
)

#: At least three levels are needed for a rank alignment to be meaningful. Two
#: levels can describe unrelated parts of a building (for example an elevation
#: that only shows roof + ground and a plan that only shows two storeys).
MIN_LEVELS_FOR_ALIGNMENT = 3
#: A level difference within this tolerance is a drafting/rounding agreement.
LEVEL_AGREEMENT_TOLERANCE_MM = 5.0
#: A plausible printed elevation range in millimetres.
MIN_LEVEL_MM = -100_000.0
MAX_LEVEL_MM = 200_000.0

OUTCOME_CONSISTENT = "consistent_level_set"
OUTCOME_DIFFERENT = "different_level_elevation"
OUTCOME_REFUSED = "level_set_alignment_refused"

REFUSAL_NO_LEVEL = "no_admitted_gk_level"
REFUSAL_TOO_FEW = "fewer_than_three_levels"
REFUSAL_SCOPE = "set_scope_unavailable"
REFUSAL_SCOPE_MISMATCH = "set_scope_mismatch"
REFUSAL_SAME_DRAWING = "same_drawing_identifier"
REFUSAL_COUNT = "level_set_count_mismatch"
REFUSAL_ALIGNMENT = "ambiguous_level_set_alignment"
#: CR31: a level comparison is only eligible inside one defensible project.
REFUSAL_PROJECT_UNRESOLVED = "project_identity_unresolved"
REFUSAL_PROJECT_MISMATCH = "project_identity_mismatch"


def _text(value: Any) -> str:
    return str(value or "").strip()


def _row_value(row: Any, key: str, default: Any = None) -> Any:
    """Read one field from a mapping or a ``sqlite3.Row`` without assuming both."""

    if row is None:
        return default
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        getter = getattr(row, "get", None)
        if callable(getter):
            try:
                return getter(key, default)
            except Exception:
                return default
        return default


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


def _table_exists(db: Any, name: str) -> bool:
    try:
        row = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
    except Exception:
        return False
    return row is not None


def _identity_row_map(db: Any, run_id: str) -> dict[str, Mapping[str, Any]]:
    """Return the primary persisted identity row per page (last one wins)."""

    if not _table_exists(db, "drawing_identities"):
        return {}
    try:
        rows = db.conn.execute(
            "SELECT * FROM drawing_identities WHERE run_id = ? "
            "ORDER BY page_uid, identity_id",
            (run_id,),
        ).fetchall()
    except Exception:
        return {}
    out: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        out[str(row["page_uid"])] = row
    return out


def _series_scope(evidence: Mapping[str, Any]) -> str | None:
    reconciliation = evidence.get("set_identity_reconciliation")
    if isinstance(reconciliation, Mapping):
        value = _text(reconciliation.get("series_key"))
        if value:
            return value
    return None


def _plausible_project_key(value: Any) -> bool:
    """A project number must be a real identifier, not a two-letter abbreviation.

    CR31 evidence: some title blocks label an unrelated slot and the extractor
    yields values such as ``VJ``.  Treating that as a second project would either
    block a legitimate single-project collection or create a false project
    boundary.  A project identifier is at least three characters and contains a
    digit; anything else is unproven, never a project authority.
    """

    text = _text(value)
    return bool(text) and len(text) >= 3 and any(ch.isdigit() for ch in text)


def _project_authority_map(
    db: Any,
    run_id: str,
    identities: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Resolve each page's native printed project identity (CR31).

    A level comparison is only eligible inside one defensible project, so two
    unrelated projects that happen to share a drawing-series number can never be
    compared.  Only an unambiguous, **native** title-block ``project_number`` is
    authority.  A filename-derived, OCR-only, fused or unrecorded origin fails
    closed.  This reads persisted evidence only and never mutates it.
    """

    fields_by_page: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    try:
        rows = db.conn.execute(
            "SELECT page_uid, field_value, method FROM titleblock_fields "
            "WHERE run_id = ? AND field_key = 'project_number' "
            "ORDER BY page_uid, field_id",
            (run_id,),
        ).fetchall()
    except Exception:
        rows = []
    for row in rows:
        value = _text(_row_value(row, "field_value"))
        if value:
            fields_by_page[str(_row_value(row, "page_uid"))].append(
                {
                    "field_value": value,
                    "method": _text(_row_value(row, "method")),
                }
            )

    out: dict[str, dict[str, Any]] = {}
    for page_uid in set(identities) | set(fields_by_page):
        identity = identities.get(page_uid)
        evidence = (
            _json_object(_row_value(identity, "evidence_json"))
            if identity is not None
            else {}
        )
        origins = evidence.get("titleblock_field_origins")
        origin = (
            _text(origins.get("project_number")).casefold()
            if isinstance(origins, Mapping)
            else ""
        )
        distinct: dict[str, Mapping[str, Any]] = {}
        for item in fields_by_page.get(page_uid, ()):
            key = norm_identifier(_text(item.get("field_value")))
            if key and key not in distinct:
                distinct[key] = item
        if len(distinct) != 1:
            out[page_uid] = {
                "project_key": None,
                "project_number": None,
                "authority": "ambiguous" if len(distinct) > 1 else "unresolved",
            }
            continue
        project_key, field = next(iter(distinct.items()))
        method = _text(field.get("method")).casefold()
        native = (
            origin == "native"
            and "ocr" not in method
            and "fused" not in method
            and "filename" not in method
            and _plausible_project_key(project_key)
        )
        out[page_uid] = {
            "project_key": project_key if native else None,
            "project_number": _text(field.get("field_value")),
            "authority": "native" if native else "unproven",
        }

    # CR31: a page may not print a project number at all (for example an
    # architectural sheet whose title block omits it).  It may inherit project
    # authority only when the *whole run* carries exactly one native printed
    # project number.  Two distinct projects in one run can never be merged by
    # inheritance, so the "same series, different project" adversarial case still
    # fails closed.
    run_project_keys = {
        str(item.get("project_key"))
        for item in out.values()
        if item.get("project_key")
    }
    if len(run_project_keys) == 1:
        inherited_key = next(iter(run_project_keys))
        inherited_number = next(
            (
                _text(item.get("project_number"))
                for item in out.values()
                if item.get("project_key") == inherited_key
            ),
            None,
        )
        for page_uid, item in out.items():
            if item.get("project_key") is None and item.get("authority") == "unresolved":
                item["project_key"] = inherited_key
                item["project_number"] = inherited_number
                item["authority"] = "single_native_project_in_run"
    return out


def _pages_for_run(db: Any, run_id: str) -> list[str]:
    try:
        rows = db.conn.execute(
            "SELECT DISTINCT page_uid FROM run_pages WHERE run_id = ? "
            "ORDER BY run_file_id, page_index",
            (run_id,),
        ).fetchall()
    except Exception:
        rows = db.conn.execute(
            "SELECT page_uid FROM pages ORDER BY page_index"
        ).fetchall()
    return [str(row["page_uid"]) for row in rows]


@dataclass(frozen=True)
class LevelMarker:
    page_uid: str
    role: str
    value_mm: float
    text: str
    block_no: int
    line_no: int
    span_no: int
    bbox: tuple[float, float, float, float]
    drawing_identifier: str | None
    series_key: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_uid": self.page_uid,
            "role": self.role,
            "value_mm": round(self.value_mm, 3),
            "text": self.text,
            "block_no": self.block_no,
            "line_no": self.line_no,
            "span_no": self.span_no,
            "bbox": [round(value, 3) for value in self.bbox],
            "drawing_identifier": self.drawing_identifier,
            "series_key": self.series_key,
        }


@dataclass(frozen=True)
class PageLevelSet:
    page_uid: str
    drawing_identifier: str | None
    series_key: str | None
    markers: tuple[LevelMarker, ...]
    project_number: str | None = None
    project_key: str | None = None
    project_authority: str = "unresolved"

    @property
    def values_mm(self) -> tuple[float, ...]:
        return tuple(marker.value_mm for marker in self.markers)

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_uid": self.page_uid,
            "drawing_identifier": self.drawing_identifier,
            "series_key": self.series_key,
            "project_number": self.project_number,
            "project_key": self.project_key,
            "project_authority": self.project_authority,
            "values_mm": [round(value, 3) for value in self.values_mm],
            "markers": [marker.to_dict() for marker in self.markers],
        }


@dataclass(frozen=True)
class LevelComparison:
    source: PageLevelSet
    target: PageLevelSet
    rank: int
    source_marker: LevelMarker
    target_marker: LevelMarker
    source_mm: float
    target_mm: float
    difference_mm: float
    agreeing_ranks: tuple[int, ...]
    level_count: int
    recovered_compatible_subgroup: bool = False

    @property
    def different(self) -> bool:
        return abs(self.difference_mm) > LEVEL_AGREEMENT_TOLERANCE_MM

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_page_uid": self.source.page_uid,
            "target_page_uid": self.target.page_uid,
            "source_drawing_identifier": self.source.drawing_identifier,
            "target_drawing_identifier": self.target.drawing_identifier,
            "project_number": self.source.project_number,
            "project_key": self.source.project_key,
            "project_authority": self.source.project_authority,
            "rank": self.rank,
            "level_count": self.level_count,
            "source_mm": round(self.source_mm, 3),
            "target_mm": round(self.target_mm, 3),
            "difference_mm": round(self.difference_mm, 3),
            "tolerance_mm": LEVEL_AGREEMENT_TOLERANCE_MM,
            "agreeing_ranks": list(self.agreeing_ranks),
            "source_marker": self.source_marker.to_dict(),
            "target_marker": self.target_marker.to_dict(),
            "source_levels_mm": [round(value, 3) for value in self.source.values_mm],
            "target_levels_mm": [round(value, 3) for value in self.target.values_mm],
            "outcome": OUTCOME_DIFFERENT if self.different else OUTCOME_CONSISTENT,
            "authority": LEVEL_CONSISTENCY_AUTHORITY,
            "physical_instance_identity": False,
            "independent_storey_identity": False,
            "geometrically_identified_level": False,
            "rank_correlated": True,
            "corroborated_correspondence": True,
            "correspondence_proven": False,
            "identity_tier": IDENTITY_TIER_RANK_CORRELATED,
            "identity_method": IDENTITY_METHOD,
            # CR31: the exact printed value is not the identity key, but the
            # ordering of the distinct printed values *is* used to assign the
            # compared rank.  Both facts are recorded so the provenance cannot
            # be read as "printed values were not used".
            "printed_value_used_for_identity": False,
            "printed_value_order_used_for_rank": True,
            "printed_value_equality_used_for_correspondence": False,
            "recovered_compatible_subgroup": self.recovered_compatible_subgroup,
            "correspondence_basis": IDENTITY_METHOD,
            "level_consistency_version": LEVEL_CONSISTENCY_VERSION,
        }


@dataclass
class LevelConsistencyResult:
    version: str = LEVEL_CONSISTENCY_VERSION
    page_sets: tuple[PageLevelSet, ...] = ()
    comparisons: tuple[LevelComparison, ...] = ()
    refused_by_page: dict[str, dict[str, int]] = None  # type: ignore[assignment]
    pages_examined: int = 0

    def __post_init__(self) -> None:
        if self.refused_by_page is None:
            self.refused_by_page = {}

    @property
    def completed_checks(self) -> int:
        return len(self.comparisons)

    @property
    def inconsistent(self) -> int:
        return sum(1 for item in self.comparisons if item.different)

    @property
    def consistent(self) -> int:
        return sum(1 for item in self.comparisons if not item.different)

    @property
    def refused(self) -> Counter:
        out: Counter = Counter()
        for counts in self.refused_by_page.values():
            out.update(counts)
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "pages_examined": self.pages_examined,
            "pages_with_level_sets": len(self.page_sets),
            "completed_checks": self.completed_checks,
            "consistent": self.consistent,
            "inconsistent": self.inconsistent,
            "refused_counts": dict(self.refused),
            "page_sets": [item.to_dict() for item in self.page_sets],
            "comparisons": [item.to_dict() for item in self.comparisons],
        }


def _level_value_mm(whole: str, fraction: str) -> float | None:
    try:
        whole_i = int(whole)
    except (TypeError, ValueError):
        return None
    fraction = fraction or ""
    if len(fraction) == 2:
        fraction_i = int(fraction) * 10
    elif len(fraction) == 3:
        fraction_i = int(fraction)
    else:
        return None
    value = whole_i * 1000
    value += -fraction_i if whole_i < 0 else fraction_i
    if value < MIN_LEVEL_MM or value > MAX_LEVEL_MM:
        return None
    return float(value)


def _markers_for_page(
    db: Any,
    page_uid: str,
    identity: Mapping[str, Any] | None,
) -> tuple[LevelMarker, ...]:
    """Read explicit ``GK`` level markers from the persisted native spans."""

    evidence = _json_object(_row_value(identity, "evidence_json")) if identity else {}
    drawing_identifier = _text(_row_value(identity, "full_identifier")) if identity else ""
    series_key = _series_scope(evidence)
    markers_by_value: dict[float, LevelMarker] = {}
    try:
        spans = db.get_spans(page_uid)
    except Exception:
        return ()
    for span in spans:
        raw_text = _text(span["text"])
        if "GK" not in raw_text.upper():
            continue
        try:
            x0 = float(span["x0"])
            y0 = float(span["y0"])
            x1 = float(span["x1"])
            y1 = float(span["y1"])
        except (TypeError, ValueError):
            continue
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        for match in _LEVEL_RE.finditer(raw_text):
            value = _level_value_mm(match.group(1), match.group(2))
            if value is None:
                continue
            if value in markers_by_value:
                continue
            markers_by_value[value] = LevelMarker(
                page_uid=page_uid,
                role="GK",
                value_mm=value,
                text=raw_text,
                block_no=int(span["block_no"]),
                line_no=int(span["line_no"]),
                span_no=int(span["span_no"]),
                bbox=(x0, y0, x1, y1),
                drawing_identifier=drawing_identifier or None,
                series_key=series_key,
            )
    return tuple(
        markers_by_value[value] for value in sorted(markers_by_value)
    )


def extract_level_sets(
    db: Any,
    run_id: str,
    identity_by_page: Mapping[str, Mapping[str, Any]] | None = None,
) -> LevelConsistencyResult:
    """Read persisted native level evidence. Pure read; never writes."""

    identities = dict(identity_by_page or _identity_row_map(db, run_id))
    projects = _project_authority_map(db, run_id, identities)
    pages = _pages_for_run(db, run_id)
    page_sets: list[PageLevelSet] = []
    refused: dict[str, dict[str, int]] = {}
    for page_uid in pages:
        identity = identities.get(page_uid)
        markers = _markers_for_page(db, page_uid, identity)
        if not markers:
            continue
        if len(markers) < MIN_LEVELS_FOR_ALIGNMENT:
            refused.setdefault(page_uid, {})[REFUSAL_TOO_FEW] = 1
            continue
        series_key = markers[0].series_key
        if not series_key:
            refused.setdefault(page_uid, {})[REFUSAL_SCOPE] = 1
            continue
        project = projects.get(page_uid) or {}
        project_key = project.get("project_key")
        if not project_key:
            # CR31: no defensible native project authority means no level
            # comparison.  This includes the unresolved/ambiguous/unproven cases.
            refused.setdefault(page_uid, {})[REFUSAL_PROJECT_UNRESOLVED] = 1
            continue
        page_sets.append(
            PageLevelSet(
                page_uid=page_uid,
                drawing_identifier=markers[0].drawing_identifier,
                series_key=series_key,
                markers=markers,
                project_number=project.get("project_number"),
                project_key=project_key,
                project_authority=str(project.get("authority") or "native"),
            )
        )
    return LevelConsistencyResult(
        page_sets=tuple(page_sets),
        refused_by_page=refused,
        pages_examined=len(pages),
    )


def _canonical_pair(
    left: PageLevelSet, right: PageLevelSet
) -> tuple[PageLevelSet, PageLevelSet]:
    if (left.page_uid, left.drawing_identifier or "") <= (
        right.page_uid,
        right.drawing_identifier or "",
    ):
        return left, right
    return right, left


def _compare_sets(
    left: PageLevelSet,
    right: PageLevelSet,
    *,
    recovered_subgroup: bool = False,
) -> tuple[list[LevelComparison], str | None]:
    """Compare two rank-aligned level sets; return comparisons and a refusal."""

    # CR31: one defensible project is a hard precondition.  A shared series
    # number alone never authorises a cross-project level comparison.
    if not left.project_key or not right.project_key:
        return [], REFUSAL_PROJECT_UNRESOLVED
    if left.project_key != right.project_key:
        return [], REFUSAL_PROJECT_MISMATCH
    if left.series_key != right.series_key:
        return [], REFUSAL_SCOPE_MISMATCH
    if (left.drawing_identifier or "") == (right.drawing_identifier or ""):
        return [], REFUSAL_SAME_DRAWING
    if len(left.markers) != len(right.markers):
        return [], REFUSAL_COUNT
    if len(left.markers) < MIN_LEVELS_FOR_ALIGNMENT:
        return [], REFUSAL_TOO_FEW
    differences = [
        abs(a.value_mm - b.value_mm) for a, b in zip(left.markers, right.markers)
    ]
    agreeing = tuple(
        index
        for index, difference in enumerate(differences)
        if difference <= LEVEL_AGREEMENT_TOLERANCE_MM
    )
    differing = [
        index
        for index, difference in enumerate(differences)
        if difference > LEVEL_AGREEMENT_TOLERANCE_MM
    ]
    # Datum anchor: the lowest level must agree; otherwise the stacks may be
    # aligned to different storey subsets.
    if not agreeing or agreeing[0] != 0:
        return [], REFUSAL_ALIGNMENT
    if len(differing) != 1:
        # Zero differences is a completed consistent check; two or more
        # differences are an ambiguous alignment, not multiple discrepancies.
        if differing:
            return [], REFUSAL_ALIGNMENT
        differing = []
    comparisons: list[LevelComparison] = []
    if not differing:
        # A consistent pair is represented once at rank 0 so it is a completed
        # check with no finding, not a candidate.
        comparisons.append(
            LevelComparison(
                source=left,
                target=right,
                rank=0,
                source_marker=left.markers[0],
                target_marker=right.markers[0],
                source_mm=left.markers[0].value_mm,
                target_mm=right.markers[0].value_mm,
                difference_mm=0.0,
                agreeing_ranks=agreeing,
                level_count=len(left.markers),
                recovered_compatible_subgroup=recovered_subgroup,
            )
        )
        return comparisons, None
    rank = differing[0]
    comparisons.append(
        LevelComparison(
            source=left,
            target=right,
            rank=rank,
            source_marker=left.markers[rank],
            target_marker=right.markers[rank],
            source_mm=left.markers[rank].value_mm,
            target_mm=right.markers[rank].value_mm,
            difference_mm=right.markers[rank].value_mm - left.markers[rank].value_mm,
            agreeing_ranks=agreeing,
            level_count=len(left.markers),
            recovered_compatible_subgroup=recovered_subgroup,
        )
    )
    return comparisons, None


def _bounded_compatible_subgroup(
    members: list[PageLevelSet],
    alignment_refused: set[str],
) -> list[LevelComparison]:
    """Recover mutually compatible pages that the modal reference excluded.

    CR30-R1 observed two pages with compatible three-level sets that were both
    excluded because neither matched the group's modal reference.  The recovery
    is deliberately bounded and signature-based: it compares **distinct level
    signatures**, never all page pairs, and it still requires the full
    corroboration gate (same project/series, all-but-one agreement, datum).  A
    numerically similar value alone never establishes correspondence.
    """

    refused = [item for item in members if item.page_uid in alignment_refused]
    if len(refused) < 2:
        return []
    by_signature: dict[tuple[float, ...], list[PageLevelSet]] = defaultdict(list)
    for item in refused:
        by_signature[item.values_mm].append(item)
    ordered = sorted(
        by_signature.items(),
        key=lambda kv: (kv[0], sorted(page.page_uid for page in kv[1])[0]),
    )[:MAX_COMPATIBLE_SUBGROUP_SIGNATURES]
    if len(ordered) < 1:
        return []

    comparisons: list[LevelComparison] = []

    # CR31 missed-subgroup case: two or more pages can share one level signature
    # that is *different from the modal signature*, so both were excluded even
    # though they are mutually compatible.  One representative comparison per
    # such signature cluster is enough to record the corroboration; it never
    # compares every pair.
    for signature, pages in ordered:
        if len(pages) < 2:
            continue
        ordered_pages = sorted(pages, key=lambda page: page.page_uid)
        left, right = _canonical_pair(ordered_pages[0], ordered_pages[1])
        recovered, refusal = _compare_sets(left, right, recovered_subgroup=True)
        if refusal is None:
            comparisons.extend(recovered)
            if len(comparisons) >= MAX_COMPATIBLE_SUBGROUP_COMPARISONS:
                return comparisons

    compared_pairs: set[tuple[tuple[float, ...], tuple[float, ...]]] = set()
    reference_done: set[tuple[float, ...]] = set()
    for index, (signature, pages) in enumerate(ordered):
        if signature in reference_done:
            continue
        reference_done.add(signature)
        reference_page = sorted(pages, key=lambda page: page.page_uid)[0]
        for other_signature, other_pages in ordered[index + 1 :]:
            if other_signature == signature:
                continue
            pair_key = tuple(sorted((signature, other_signature)))  # type: ignore[arg-type]
            if pair_key in compared_pairs:
                continue
            other_page = sorted(other_pages, key=lambda page: page.page_uid)[0]
            left, right = _canonical_pair(reference_page, other_page)
            recovered, refusal = _compare_sets(
                left, right, recovered_subgroup=True
            )
            if refusal is not None:
                continue
            compared_pairs.add(pair_key)
            comparisons.extend(recovered)
            if len(comparisons) >= MAX_COMPATIBLE_SUBGROUP_COMPARISONS:
                return comparisons
    return comparisons


def detect_level_consistency(
    db: Any,
    run_id: str,
    identity_by_page: Mapping[str, Mapping[str, Any]] | None = None,
) -> LevelConsistencyResult:
    """Compare rank-aligned ``GK`` level sets inside one project and series.

    A deterministic consensus reference is chosen per
    ``(series, project, level count)`` group.  Every other page in the group is
    compared to that reference exactly once; this is not an all-pairs subject
    match.  A bounded signature-level compatible-subgroup pass may recover a
    mutually compatible pair that the modal reference excluded.  Two unrelated
    projects that share a series number are never compared.
    """

    result = extract_level_sets(db, run_id, identity_by_page)
    groups: dict[tuple[str, int], list[PageLevelSet]] = defaultdict(list)
    for page_set in result.page_sets:
        groups[(str(page_set.series_key), len(page_set.markers))].append(page_set)

    comparisons: list[LevelComparison] = []
    refused = {page: dict(counts) for page, counts in result.refused_by_page.items()}
    recovered_pages: set[str] = set()
    for _key, group_members in sorted(groups.items()):
        by_project: dict[str, list[PageLevelSet]] = defaultdict(list)
        for page_set in group_members:
            by_project[str(page_set.project_key)].append(page_set)
        if len(by_project) > 1:
            # A shared series/count is not project authority.  A singleton
            # project cannot be matched to another project, so it is refused
            # explicitly instead of being silently skipped.
            for project_members in by_project.values():
                if len(project_members) < 2:
                    for page_set in project_members:
                        refused.setdefault(page_set.page_uid, {})[
                            REFUSAL_PROJECT_MISMATCH
                        ] = (
                            refused.setdefault(page_set.page_uid, {}).get(
                                REFUSAL_PROJECT_MISMATCH, 0
                            )
                            + 1
                        )
        for _project_key, members in sorted(by_project.items()):
            if len(members) < 2:
                continue
            # Consensus reference: the most common level-value signature; ties
            # are broken by drawing identifier/page uid so the result is
            # deterministic.
            signatures = Counter(page_set.values_mm for page_set in members)
            best_signature, best_count = sorted(
                signatures.items(), key=lambda item: (-item[1], item[0])
            )[0]
            reference = sorted(
                (page_set for page_set in members if page_set.values_mm == best_signature),
                key=lambda page_set: (page_set.drawing_identifier or "", page_set.page_uid),
            )[0]
            alignment_refused: set[str] = set()
            for page_set in members:
                if page_set.page_uid == reference.page_uid:
                    continue
                left, right = _canonical_pair(reference, page_set)
                pair_comparisons, refusal = _compare_sets(left, right)
                if refusal is not None:
                    for page in (left.page_uid, right.page_uid):
                        refused.setdefault(page, {})[refusal] = (
                            refused.setdefault(page, {}).get(refusal, 0) + 1
                        )
                    if refusal == REFUSAL_ALIGNMENT:
                        alignment_refused.add(left.page_uid)
                        alignment_refused.add(right.page_uid)
                    continue
                comparisons.extend(pair_comparisons)

            # CR31 bounded compatible-subgroup recovery.  Only pages that failed
            # the *alignment* gate against the modal reference are reconsidered;
            # the same full corroboration gate still applies.
            if alignment_refused:
                recovered = _bounded_compatible_subgroup(members, alignment_refused)
                for item in recovered:
                    page_uids = (item.source.page_uid, item.target.page_uid)
                    recovered_pages.update(page_uids)
                    for page_uid in page_uids:
                        counts = refused.get(page_uid)
                        if counts and counts.get(REFUSAL_ALIGNMENT):
                            counts[REFUSAL_ALIGNMENT] -= 1
                            if counts[REFUSAL_ALIGNMENT] <= 0:
                                counts.pop(REFUSAL_ALIGNMENT, None)
                    comparisons.append(item)

    # A page whose level count differs from the modal count in its project and
    # series was not compared. Record that explicitly rather than presenting a
    # silent skip as a clean result.
    series_counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for page_set in result.page_sets:
        series_counts[
            (str(page_set.series_key), str(page_set.project_key))
        ][len(page_set.markers)] += 1
    for (series, project), counter in series_counts.items():
        if len(counter) <= 1:
            continue
        modal_count, modal_n = sorted(
            counter.items(), key=lambda item: (-item[1], item[0])
        )[0]
        tied = [count for count, n in counter.items() if n == modal_n]
        for page_set in result.page_sets:
            if (
                str(page_set.series_key) != series
                or str(page_set.project_key) != project
            ):
                continue
            if page_set.page_uid in recovered_pages:
                continue
            if len(page_set.markers) != modal_count or len(tied) > 1:
                refused.setdefault(page_set.page_uid, {})[REFUSAL_COUNT] = (
                    refused.setdefault(page_set.page_uid, {}).get(REFUSAL_COUNT, 0) + 1
                )

    # Stable order and de-duplication by canonical identity.
    seen: set[tuple[Any, ...]] = set()
    ordered: list[LevelComparison] = []
    for item in sorted(
        comparisons,
        key=lambda item: (
            item.source.series_key or "",
            item.source.project_key or "",
            item.source.page_uid,
            item.target.page_uid,
            item.rank,
        ),
    ):
        key = (
            item.source.series_key,
            item.source.project_key,
            item.source.page_uid,
            item.target.page_uid,
            item.rank,
            round(item.source_mm, 1),
            round(item.target_mm, 1),
        )
        if key in seen:
            continue
        seen.add(key)
        ordered.append(item)
    return LevelConsistencyResult(
        page_sets=result.page_sets,
        comparisons=tuple(ordered),
        refused_by_page=refused,
        pages_examined=result.pages_examined,
    )


def candidate_pages(db: Any, run_id: str) -> list[str]:
    """Adaptive-plan selection: pages with three GK levels and project authority."""

    result = extract_level_sets(db, run_id)
    return [page_set.page_uid for page_set in result.page_sets]


def summarise_for_coverage(db: Any, run_id: str) -> dict[str, Any]:
    result = detect_level_consistency(db, run_id)
    distinct_claims = {
        (
            item.source.series_key,
            item.source.project_key,
            item.rank,
            round(item.source_mm, 1),
            round(item.target_mm, 1),
        )
        for item in result.comparisons
        if item.different
    }
    return {
        "version": result.version,
        "pages_with_level_sets": len(result.page_sets),
        "completed_checks": result.completed_checks,
        "consistent": result.consistent,
        "inconsistent": result.inconsistent,
        "distinct_claims": len(distinct_claims),
        "refused_counts": dict(result.refused),
        "pages_examined": result.pages_examined,
        # CR31 identity honesty.  Every completed check is a numerical rank
        # correlation, never an independently identified storey.
        "identity_method": IDENTITY_METHOD,
        "identity_tier": IDENTITY_TIER_RANK_CORRELATED,
        "independent_storey_identity_comparisons": 0,
        "rank_correlated_comparisons": result.completed_checks,
        "correspondence_proven_comparisons": 0,
        "recovered_compatible_subgroup": sum(
            1 for item in result.comparisons if item.recovered_compatible_subgroup
        ),
        "project_identity_unresolved_pages": int(
            result.refused.get(REFUSAL_PROJECT_UNRESOLVED, 0)
        ),
        "project_identity_mismatch_refusals": int(
            result.refused.get(REFUSAL_PROJECT_MISMATCH, 0)
        ),
    }


class LevelElevationConsistency(Rule):
    """R-J6 — two drawings print different elevations at one rank-correlated level.

    CR31: this is *not* an independently identified storey comparison.  The rule
    correlates levels by their ascending rank inside one project/series and
    states that limitation explicitly in the finding text.
    """

    rule_id = LEVEL_CONSISTENCY_RULE_ID
    rule_version = LEVEL_CONSISTENCY_VERSION
    category = LEVEL_CONSISTENCY_CATEGORY
    title_is = "GK-hæðarkóti í samsvarandi röð innan hæðarsetts er ólíkur á tveimur teikningum"
    description_is = (
        "Ber saman prentuð GK-gólfkóta-hæðarkóta á tveimur auðkenndum "
        "teikningum í sama verkefni og sömu teikningaseríu. Hæðin er pöruð eftir "
        "röðinni í hæðarsettinu (lægsta hæð fyrst), ekki eftir nákvæmu tölugildi; "
        "röðin er því töluleg röðunartenging, ekki sjálfstætt auðkennd hæð. "
        "Aðeins er borið saman þegar að minnsta kosti þrjár hæðir eru til staðar, "
        "báðar teikningar bera sama staðfesta verkefnisnúmer og allar nema ein "
        "hæð samræmast innan skráðs vikmarks. Mismunur er vélræn ábending um "
        "ósamræmi milli teikninga, ekki staðfest hönnunarvilla, ekki útgáfuröð og "
        "ekki fullyrðing um sama líkamlega ástand."
    )
    default_severity = SEV_INQUIRY
    requires = ("drawing_identities", "text_spans")

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        try:
            detection = detect_level_consistency(
                ctx.db, ctx.run_id, ctx.identity_by_page
            )
        except Exception as exc:  # fail closed; never a fabricated difference
            result.add_eval(
                "run",
                ctx.run_id,
                EVAL_NOT_APPLICABLE,
                examined=0,
                applicable=0,
                reason=(
                    "level evidence could not be read: "
                    f"{type(exc).__name__}"
                ),
            )
            return result

        comparisons_by_page: dict[str, list[LevelComparison]] = defaultdict(list)
        for item in detection.comparisons:
            comparisons_by_page[item.source.page_uid].append(item)
            comparisons_by_page[item.target.page_uid].append(item)

        for page_uid in sorted(ctx.page_index_by_page):
            comparisons = comparisons_by_page.get(page_uid, [])
            refused = detection.refused_by_page.get(page_uid, {})
            if not comparisons:
                reason = (
                    "no aligned GK level set was qualified on this page"
                )
                if refused:
                    reason += f"; refused evidence: {_refusal_phrase(refused)}"
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_NOT_APPLICABLE,
                    examined=0,
                    applicable=0,
                    reason=reason,
                    details={"refused_counts": dict(refused)},
                )
                continue
            inconsistent = [item for item in comparisons if item.different]
            details = {
                "completed_checks": len(comparisons),
                "consistent": len(comparisons) - len(inconsistent),
                "inconsistent": len(inconsistent),
                "refused_counts": dict(refused),
                "level_consistency_version": detection.version,
            }
            if inconsistent:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CANDIDATE,
                    examined=len(comparisons),
                    applicable=1,
                    reason=(
                        f"{len(inconsistent)} rank-correlated level pair(s) "
                        "print a different elevation on two drawings"
                    ),
                    details=details,
                )
            else:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CLEAN,
                    examined=len(comparisons),
                    applicable=1,
                    reason=(
                        f"{len(comparisons)} rank-correlated level pair(s) agree "
                        "within the documented tolerance"
                    ),
                    details=details,
                )

        for item in detection.comparisons:
            if item.different:
                result.candidates.append(self._candidate(ctx, item))

        result.add_eval(
            "run",
            ctx.run_id,
            EVAL_CANDIDATE
            if detection.inconsistent
            else (
                EVAL_CLEAN if detection.completed_checks else EVAL_NOT_APPLICABLE
            ),
            examined=len(detection.page_sets),
            applicable=len(detection.page_sets),
            reason=(
                f"{len(detection.page_sets)} page(s) with a rank-correlatable GK "
                f"level set; {detection.completed_checks} completed comparison(s), "
                f"{detection.consistent} consistent, "
                f"{detection.inconsistent} different"
            ),
            details={
                "pages_with_level_sets": len(detection.page_sets),
                "completed_checks": detection.completed_checks,
                "consistent": detection.consistent,
                "inconsistent": detection.inconsistent,
                "refused_counts": dict(detection.refused),
                "identity_tier": IDENTITY_TIER_RANK_CORRELATED,
                "identity_method": IDENTITY_METHOD,
                "level_consistency_version": detection.version,
            },
        )
        return result

    def _candidate(self, ctx: RuleContext, item: LevelComparison) -> Any:
        source_page = item.source.page_uid
        target_page = item.target.page_uid
        source_rel = ctx.rel_path(source_page)
        target_rel = ctx.rel_path(target_page)
        source_id = item.source.drawing_identifier or ctx.drawing_id(source_page)
        target_id = item.target.drawing_identifier or ctx.drawing_id(target_page)
        agreeing_source_rank = item.agreeing_ranks[0] if item.agreeing_ranks else 0
        agreeing_target_rank = agreeing_source_rank
        source_agree = item.source.markers[agreeing_source_rank]
        target_agree = item.target.markers[agreeing_target_rank]
        evidence: list[EvidenceRef] = [
            EvidenceRef(
                side="source",
                role="source_gk_level_marker",
                anchor_text=item.source_marker.text,
                page_uid=source_page,
                rel_path=source_rel,
                block_no=item.source_marker.block_no,
                line_no=item.source_marker.line_no,
                span_no=item.source_marker.span_no,
                target_identifier=source_id,
                x0=item.source_marker.bbox[0],
                y0=item.source_marker.bbox[1],
                x1=item.source_marker.bbox[2],
                y1=item.source_marker.bbox[3],
                note=(
                    f"GK level rank {item.rank} of {item.level_count} at "
                    f"{item.source_mm / 1000.0:.3f} m"
                ),
                ordinal=0,
            ),
            EvidenceRef(
                side="target",
                role="target_gk_level_marker",
                anchor_text=item.target_marker.text,
                page_uid=target_page,
                rel_path=target_rel,
                block_no=item.target_marker.block_no,
                line_no=item.target_marker.line_no,
                span_no=item.target_marker.span_no,
                target_identifier=target_id,
                x0=item.target_marker.bbox[0],
                y0=item.target_marker.bbox[1],
                x1=item.target_marker.bbox[2],
                y1=item.target_marker.bbox[3],
                note=(
                    f"GK level rank {item.rank} of {item.level_count} at "
                    f"{item.target_mm / 1000.0:.3f} m"
                ),
                ordinal=1,
            ),
            EvidenceRef(
                side="source",
                role="source_corroborating_level",
                anchor_text=source_agree.text,
                page_uid=source_page,
                rel_path=source_rel,
                block_no=source_agree.block_no,
                line_no=source_agree.line_no,
                span_no=source_agree.span_no,
                target_identifier=source_id,
                x0=source_agree.bbox[0],
                y0=source_agree.bbox[1],
                x1=source_agree.bbox[2],
                y1=source_agree.bbox[3],
                note=(
                    f"agreeing rank {agreeing_source_rank}: "
                    f"{source_agree.value_mm / 1000.0:.3f} m"
                ),
                ordinal=2,
            ),
            EvidenceRef(
                side="target",
                role="target_corroborating_level",
                anchor_text=target_agree.text,
                page_uid=target_page,
                rel_path=target_rel,
                block_no=target_agree.block_no,
                line_no=target_agree.line_no,
                span_no=target_agree.span_no,
                target_identifier=target_id,
                x0=target_agree.bbox[0],
                y0=target_agree.bbox[1],
                x1=target_agree.bbox[2],
                y1=target_agree.bbox[3],
                note=(
                    f"agreeing rank {agreeing_target_rank}: "
                    f"{target_agree.value_mm / 1000.0:.3f} m"
                ),
                ordinal=3,
            ),
        ]
        source_label = source_id or source_rel or source_page
        target_label = target_id or target_rel or target_page
        summary = (
            f"Á teikningunni {source_label} er GK-hæðarkóti í röð {item.rank + 1} "
            f"af {item.level_count} skráður {item.source_mm / 1000.0:.3f} m, en "
            f"á teikningunni {target_label} er hæðin í sömu röð "
            f"{item.target_mm / 1000.0:.3f} m. Munurinn er "
            f"{item.difference_mm:+.0f} mm."
        )
        detail = (
            f"Báðar teikningar bera sama staðfesta verkefnisnúmer "
            f"({item.source.project_number or 'óþekkt'}) og tilheyra sama "
            f"teikningasafni/seríu (scope {item.source.series_key or 'óþekkt'}). "
            f"Þær bera {item.level_count} aðskilda GK-gólfkóta. Hæðirnar eru "
            "paraðar eftir hækkandi röð innan settsins, ekki eftir nákvæmu "
            "tölugildi; þetta er töluleg röðunartenging, ekki sjálfstætt "
            "auðkennd hæð. Eftirfarandi hæðir samræmast innan "
            f"{LEVEL_AGREEMENT_TOLERANCE_MM:.0f} mm vikmarks og staðfesta "
            "röðunina: "
            + ", ".join(
                f"röð {rank + 1}: "
                f"{item.source.markers[rank].value_mm / 1000.0:.3f} m = "
                f"{item.target.markers[rank].value_mm / 1000.0:.3f} m"
                for rank in item.agreeing_ranks
            )
            + ". Aðeins ein hæð í settinu víkur frá. Þetta er vélræn ábending "
            "um ósamræmi milli teikninga; ekki er fullyrt hvor hæðin er rétt, að "
            "um hönnunarvillu sé að ræða, að um útgáfuröð sé að ræða eða að um "
            "sama líkamlega ástand sé að ræða."
        )
        return make_candidate(
            self,
            confidence=CONF_STRONG,
            severity=SEV_INQUIRY,
            title_is=self.title_is,
            summary_is=summary,
            detail_is=detail,
            reviewer_action_is=(
                "Berðu saman GK-hæðarkótana á báðum teikningunum og staðfestu "
                "hvort hæðin, röðin eða teikningin er rétt."
            ),
            uncertainty_is=(
                "Hæðir eru paraðar eftir röð innan settsins, ekki eftir nákvæmu "
                "tölugildi; röðunin er töluleg tenging, ekki sjálfstætt auðkennd "
                "hæð. Ef teikning sýnir aðra undirmengi hæða getur röðun ekki "
                "staðist og þá er ekki borið saman. Mismunur er rannsóknaratriði, "
                "ekki staðfest villa."
            ),
            source_identifier=source_id,
            target_identifiers=[
                target_id or target_label,
                f"rank:{item.rank + 1}/{item.level_count}",
            ],
            comparison={
                "series_key": item.source.series_key,
                "project_number": item.source.project_number,
                "project_key": item.source.project_key,
                "project_authority": item.source.project_authority,
                "rank": item.rank,
                "level_count": item.level_count,
                "source_page_uid": source_page,
                "target_page_uid": target_page,
                "source_drawing_identifier": source_id,
                "target_drawing_identifier": target_id,
                "source_mm": round(item.source_mm, 3),
                "target_mm": round(item.target_mm, 3),
                "difference_mm": round(item.difference_mm, 3),
                "tolerance_mm": LEVEL_AGREEMENT_TOLERANCE_MM,
                "agreeing_ranks": list(item.agreeing_ranks),
                "source_levels_mm": [round(value, 3) for value in item.source.values_mm],
                "target_levels_mm": [round(value, 3) for value in item.target.values_mm],
                "authority": LEVEL_CONSISTENCY_AUTHORITY,
                "physical_instance_identity": False,
                "independent_storey_identity": False,
                "geometrically_identified_level": False,
                "rank_correlated": True,
                "corroborated_correspondence": True,
                "correspondence_proven": False,
                "identity_tier": IDENTITY_TIER_RANK_CORRELATED,
                "identity_method": IDENTITY_METHOD,
                "printed_value_used_for_identity": False,
                "printed_value_order_used_for_rank": True,
                "printed_value_equality_used_for_correspondence": False,
                "recovered_compatible_subgroup": item.recovered_compatible_subgroup,
                "correspondence_basis": IDENTITY_METHOD,
                "level_consistency_version": LEVEL_CONSISTENCY_VERSION,
            },
            fingerprint_seed=(
                "level_consistency",
                item.source.series_key or "",
                item.source.project_key or "",
                item.rank,
                item.source.page_uid,
                item.target.page_uid,
                round(item.source_mm, 1),
                round(item.target_mm, 1),
            ),
            group_key=stable_hash(
                "group",
                self.rule_id,
                item.source.series_key or "",
                item.source.project_key or "",
                item.rank,
                round(item.source_mm, 1),
                round(item.target_mm, 1),
            ),
            drawings=[
                ctx.drawing_ref("source", source_page, 0),
                ctx.drawing_ref("target", target_page, 1),
            ],
            evidence=evidence,
        )


def _refusal_phrase(counts: Mapping[str, int]) -> str:
    labels = {
        REFUSAL_NO_LEVEL: "no explicit GK level marker",
        REFUSAL_TOO_FEW: "fewer than three distinct GK levels",
        REFUSAL_SCOPE: "native set/series scope unavailable",
        REFUSAL_SCOPE_MISMATCH: "different set/series scope",
        REFUSAL_SAME_DRAWING: "same drawing identifier",
        REFUSAL_COUNT: "different number of GK levels",
        REFUSAL_ALIGNMENT: "ambiguous level-set alignment",
        REFUSAL_PROJECT_UNRESOLVED: "native printed project identity unresolved",
        REFUSAL_PROJECT_MISMATCH: "different printed project identity",
    }
    return "; ".join(
        f"{count} x {labels.get(reason, reason)}"
        for reason, count in sorted(counts.items())
    )


__all__ = [
    "IDENTITY_METHOD",
    "IDENTITY_TIER_CORROBORATED_UNPROVEN",
    "IDENTITY_TIER_RANK_CORRELATED",
    "LEVEL_CONSISTENCY_AUTHORITY",
    "LEVEL_CONSISTENCY_CATEGORY",
    "LEVEL_CONSISTENCY_RULE_ID",
    "LEVEL_CONSISTENCY_VERSION",
    "LEVEL_AGREEMENT_TOLERANCE_MM",
    "MAX_COMPATIBLE_SUBGROUP_COMPARISONS",
    "MAX_COMPATIBLE_SUBGROUP_SIGNATURES",
    "MIN_LEVELS_FOR_ALIGNMENT",
    "OUTCOME_CONSISTENT",
    "OUTCOME_DIFFERENT",
    "REFUSAL_PROJECT_MISMATCH",
    "REFUSAL_PROJECT_UNRESOLVED",
    "LevelComparison",
    "LevelConsistencyResult",
    "LevelElevationConsistency",
    "LevelMarker",
    "PageLevelSet",
    "candidate_pages",
    "detect_level_consistency",
    "extract_level_sets",
    "summarise_for_coverage",
]
