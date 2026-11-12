"""CONSTRUCTION REVIEW-10 — door/window type schedule coverage (R-J3).

The application already extracts a project's architectural drawings and their
printed title-block identities. A real building set normally contains a
dedicated *door and window schedule* drawing that defines each opening type
(``H1``..``H4`` for doors, ``G1``..``G7`` for windows in the Icelandic
convention), and the plans/elevations reference those same printed type marks.

This module implements one bounded, value-independent documentary coordination
check:

``R-J3``
    A printed opening type is referenced on an architectural plan/elevation of
    the *same drawing series* but is not defined by that project's door/window
    schedule.

The correspondence is the printed **type mark** (plus the schedule's drawing
series), never the measured value. The module therefore does not compare
opening dimensions: a door/window schedule normally states a fabricated
(clear) size while a plan/elevation may print a structural/rough opening, so a
naive value comparison would manufacture defects. Dimensions are recorded as
reviewer evidence only, not compared.

Design boundaries (deliberately narrow, fail-closed):

* The schedule page must be positively identified by a printed title that names
  a door/window schedule *and* it must define at least two distinct printed
  ``H``/``G`` type marks. A plan or elevation titled ``GRUNNMYND``/``ÚTLIT`` is
  never a schedule.
* Only the Icelandic ``H`` (hurð) / ``G`` (gluggi) type families are admitted.
  The ambiguous ``D``/``V`` conventions are refused: CR8 established that those
  marks were detail/view identifiers in the available material, not proven
  openings.
* Occurrence pages must carry a printed drawing identity, share the schedule's
  drawing series, and print an architectural view word (plan/elevation/section
  /detail). Plumbing/electrical/ventilation legends are excluded: a real
  plumbing legend printed ``G1``..``G8`` and must never be mistaken for window
  types.
* A drawing series without an admitable schedule is not applicable, not a
  finding. A missing door *or* window schedule simply suppresses the check for
  that family.
* A short printed mark (``H1``) is a *type* designation, not a physical
  opening instance. A repeated occurrence is a repeated use of one type, not a
  unique physical door/window.

No schema, comparator, provider, OCR-model, scheduler, installer or installed
data is touched. The rule reads only the already-persisted native
``text_spans`` and ``drawing_identities`` rows.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from .constants import (
    CAT_OPENING_SCHEDULE,
    CONF_STRONG,
    EVAL_CANDIDATE,
    EVAL_CLEAN,
    EVAL_NOT_APPLICABLE,
    SEV_INQUIRY,
)
from .findings import EvidenceRef, Rule, RuleContext, RuleResult, make_candidate
from .index_store import stable_hash

#: Version of the opening-schedule coverage method. A behavioural change to the
#: admission rules is a new version recorded in every finding and coverage row.
OPENING_SCHEDULE_VERSION = "1.0.1"
OPENING_SCHEDULE_RULE_ID = "R-J3"
OPENING_SCHEDULE_CATEGORY = CAT_OPENING_SCHEDULE

#: Authority of an admitted coverage result. It is type-level documentary
#: coordination, never a confirmed design defect and never a physical-instance
#: identity.
OPENING_SCHEDULE_AUTHORITY = "type_level_documentary_correspondence_not_physical_instance"

STATUS_COMPLETED = "completed"
STATUS_PARTIAL = "partial"
STATUS_NOT_APPLICABLE = "not_applicable"

#: The only admitted opening type families. ``H`` = hurð (door), ``G`` = gluggi
#: (window). The mapping is the Icelandic drawing convention and is grounded in
#: the schedule title itself; see the module docstring for why ``D``/``V`` are
#: refused.
_FAMILY_BY_PREFIX = {"H": "door", "G": "window"}
_PREFIX_BY_FAMILY = {value: key for key, value in _FAMILY_BY_PREFIX.items()}

_MARK_RE = re.compile(r"(?<![A-Za-z0-9])([HG])(\d{1,2})(?![A-Za-z0-9])")
_SERIES_RE = re.compile(r"^([A-Za-z0-9]+)-\d+$")

#: Accent fold for the printed (often partly lossy) PDF text. U+FFFD is removed
#: before folding because several older Icelandic PDFs lose ``Ð``/``ð`` to the
#: replacement character during extraction.
_ACCENT_FOLD = str.maketrans(
    {
        "á": "a",
        "í": "i",
        "ý": "y",
        "ó": "o",
        "ú": "u",
        "é": "e",
        "ö": "o",
        "æ": "ae",
        "ð": "d",
        "þ": "th",
        "Á": "a",
        "Í": "i",
        "Ý": "y",
        "Ó": "o",
        "Ú": "u",
        "É": "e",
        "Ö": "o",
        "Æ": "ae",
        "Ð": "d",
        "Þ": "th",
    }
)

#: Refusal / exclusion reason vocabulary (stable diagnostic strings).
REFUSAL_SCHEDULE_NO_MARKS = "schedule_title_without_type_marks"
REFUSAL_SCHEDULE_NO_DRAWING_ID = "schedule_without_printed_drawing_identifier"
REFUSAL_SCHEDULE_FILENAME_ONLY = "schedule_identity_is_filename_only"
REFUSAL_OCCURRENCE_NOT_VIEW = "page_is_not_an_architectural_view"
REFUSAL_OCCURRENCE_NON_ARCH = "non_architectural_discipline"
REFUSAL_OCCURRENCE_NO_DRAWING_ID = "occurrence_without_printed_drawing_identifier"
REFUSAL_OCCURRENCE_FILENAME_ONLY = "occurrence_identity_is_filename_only"
REFUSAL_OCCURRENCE_NO_SERIES = "occurrence_has_no_drawing_series"
REFUSAL_OCCURRENCE_NO_SCHEDULE = "no_schedule_for_drawing_series"
REFUSAL_OCCURRENCE_DIFFERENT_PROJECT = "different_printed_project"
REFUSAL_FAMILY_NOT_SCHEDULED = "opening_type_family_not_scheduled"


def _fold(value: Any) -> str:
    text = str(value or "").replace("\ufffd", "")
    return text.lower().translate(_ACCENT_FOLD)


def _series(identifier: Any) -> str | None:
    text = str(identifier or "").strip()
    match = _SERIES_RE.match(text)
    return match.group(1) if match else None


def _title_of(identity: Mapping[str, Any] | None) -> str | None:
    """The printed drawing title, tolerant of the two title-block conventions.

    Some producers put the drawing name in the title field, others in the
    drawing-type field. The cue classification only needs the printed words, so
    either is accepted; the *identity* still comes from the printed drawing
    number, never from the title.
    """

    if not identity:
        return None
    title = identity.get("drawing_title") or identity.get("drawing_type")
    return str(title) if title else None


def _is_schedule_title(title: Any) -> bool:
    """True for a printed door and/or window schedule title.

    A schedule title must name a door/window and a schedule/drawing context.
    ``GLUGGATEIKNING`` / ``HURÐA OG GLUGGATEIKNING`` / ``DYRASKÝRSLA`` /
    ``DOOR AND WINDOW SCHEDULE`` all qualify; an ordinary plan/elevation title
    never does.
    """

    folded = _fold(title)
    if not folded:
        return False
    has_door = ("hur" in folded) or ("dyr" in folded) or ("door" in folded)
    has_window = ("glugg" in folded) or ("window" in folded)
    has_schedule = any(
        word in folded
        for word in (
            "teikning",
            "skra",
            "skyrsla",
            "schedule",
            "tafla",
            "yfirlit",
        )
    )
    if has_door and has_window and has_schedule:
        return True
    return bool((has_door or has_window) and has_schedule)


def _is_architectural_view(title: Any) -> bool:
    folded = _fold(title)
    return any(
        word in folded
        for word in (
            "grunnmynd",
            "grunnplan",
            "plan",
            "utlit",
            "gatmal",
            "asynd",
            "sneid",
            "snid",
            "deili",
            "elevation",
            "section",
            "detail",
            "floor plan",
        )
    )


def _is_non_architectural(title: Any, discipline: Any) -> bool:
    folded = _fold(title)
    folded_disc = _fold(discipline)
    haystack = folded + " " + folded_disc
    return any(
        word in haystack
        for word in (
            "lagn",
            "raflagn",
            "loftraes",
            "vatnsu",
            "fraveit",
            "hitaveit",
            "rafmagn",
            "plumbing",
            "electrical",
            "ventilation",
            "heating",
        )
    )


def _round(value: Any, digits: int = 3) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(number, digits)


@dataclass(frozen=True)
class MarkToken:
    """One printed opening type mark on one page."""

    mark: str
    family: str
    page_uid: str
    rel_path: str | None
    page_index: int | None
    drawing_identifier: str | None
    series: str | None
    text: str
    x0: float | None = None
    y0: float | None = None
    x1: float | None = None
    y1: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "mark": self.mark,
            "family": self.family,
            "page_uid": self.page_uid,
            "rel_path": self.rel_path,
            "page_index": self.page_index,
            "drawing_identifier": self.drawing_identifier,
            "series": self.series,
            "text": self.text,
            "bbox": [_round(self.x0), _round(self.y0), _round(self.x1), _round(self.y1)],
        }


@dataclass(frozen=True)
class SchedulePage:
    page_uid: str
    rel_path: str | None
    page_index: int | None
    drawing_identifier: str
    series: str | None
    title: str | None
    defined_marks: tuple[str, ...]
    families: tuple[str, ...]
    marks: tuple[MarkToken, ...]
    project_number: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "page_uid": self.page_uid,
            "rel_path": self.rel_path,
            "page_index": self.page_index,
            "drawing_identifier": self.drawing_identifier,
            "series": self.series,
            "title": self.title,
            "defined_marks": list(self.defined_marks),
            "families": list(self.families),
            "project_number": self.project_number,
        }


@dataclass
class OpeningScheduleResult:
    version: str = OPENING_SCHEDULE_VERSION
    authority: str = OPENING_SCHEDULE_AUTHORITY
    schedule_pages: list[SchedulePage] = field(default_factory=list)
    occurrences: list[MarkToken] = field(default_factory=list)
    undefined: list[MarkToken] = field(default_factory=list)
    refused: dict[str, int] = field(default_factory=dict)
    excluded_pages: list[dict[str, Any]] = field(default_factory=list)
    pages_examined: int = 0
    pages_applicable: int = 0
    #: Native printed project number per page. Used only to keep two projects
    #: that share a drawing-number series apart; never an opening identity.
    project_by_page: dict[str, str] = field(default_factory=dict)

    @property
    def completed_checks(self) -> int:
        return len(self.occurrences)

    @property
    def consistent(self) -> int:
        return len(self.occurrences) - len(self.undefined)

    @property
    def inconsistent(self) -> int:
        return len(self.undefined)

    @property
    def status(self) -> str:
        if self.completed_checks:
            return STATUS_COMPLETED
        if self.schedule_pages or self.refused or self.excluded_pages:
            return STATUS_PARTIAL
        return STATUS_NOT_APPLICABLE

    @property
    def defined_marks(self) -> tuple[str, ...]:
        out: list[str] = []
        for schedule in self.schedule_pages:
            for mark in schedule.defined_marks:
                if mark not in out:
                    out.append(mark)
        return tuple(sorted(out))

    def undefined_by_page(self) -> dict[str, list[MarkToken]]:
        grouped: dict[str, list[MarkToken]] = {}
        for token in self.undefined:
            grouped.setdefault(token.page_uid, []).append(token)
        return grouped

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "authority": self.authority,
            "schedule_pages": [item.to_dict() for item in self.schedule_pages],
            "occurrences": [item.to_dict() for item in self.occurrences],
            "undefined": [item.to_dict() for item in self.undefined],
            "refused_counts": dict(sorted(self.refused.items())),
            "excluded_pages": list(self.excluded_pages),
            "pages_examined": self.pages_examined,
            "pages_applicable": self.pages_applicable,
            "completed_checks": self.completed_checks,
            "consistent": self.consistent,
            "inconsistent": self.inconsistent,
            "defined_marks": list(self.defined_marks),
            "status": self.status,
        }


def _marks_on_page(
    db: Any,
    page_uid: str,
    identity: Mapping[str, Any] | None,
    rel_path: str | None,
    page_index: int | None,
) -> list[MarkToken]:
    """Extract printed ``H``/``G`` type marks from one page's native spans."""

    identifier = identity.get("full_identifier") if identity else None
    series = _series(identifier)
    out: list[MarkToken] = []
    for span in db.get_spans(page_uid):
        text = str(span["text"] or "")
        for match in _MARK_RE.finditer(text):
            prefix = match.group(1)
            number = match.group(2)
            out.append(
                MarkToken(
                    mark=f"{prefix}{number}",
                    family=_FAMILY_BY_PREFIX[prefix],
                    page_uid=page_uid,
                    rel_path=rel_path,
                    page_index=page_index,
                    drawing_identifier=identifier,
                    series=series,
                    text=text.strip(),
                    x0=span["x0"],
                    y0=span["y0"],
                    x1=span["x1"],
                    y1=span["y1"],
                )
            )
    return out


def _pages_with_marks(db: Any, run_id: str) -> set[str]:
    """One bounded scan: pages whose native spans contain an H/G type token.

    This avoids a per-page round trip over every drawing. It does not admit a
    mark; :func:`_marks_on_page` still re-reads the page's spans and the rule
    applies every schedule/view/series gate.
    """

    try:
        rows = db.conn.execute(
            "SELECT rp.page_uid, ts.text FROM text_spans ts "
            "JOIN run_pages rp ON rp.page_uid = ts.page_uid "
            "WHERE rp.run_id = ?",
            (run_id,),
        ).fetchall()
    except Exception:
        return set()
    pages: set[str] = set()
    for row in rows:
        if _MARK_RE.search(str(row["text"] or "")):
            pages.add(str(row["page_uid"]))
    return pages


def _page_rows(db: Any, run_id: str) -> list[dict[str, Any]]:
    rows = db.conn.execute(
        """
        SELECT rp.page_uid, rp.page_index, rf.rel_path
        FROM run_pages rp
        JOIN run_files rf ON rf.run_file_id = rp.run_file_id
        WHERE rp.run_id = ?
        ORDER BY rf.rel_path, rp.page_index
        """,
        (run_id,),
    ).fetchall()
    identities = db.conn.execute(
        "SELECT * FROM drawing_identities WHERE run_id = ? ORDER BY identity_id",
        (run_id,),
    ).fetchall()
    # Match DetectionController._build_context: keep the last identity row for a
    # page (the primary identity), so a page is never duplicated by a secondary
    # identity row.
    by_page: dict[str, Mapping[str, Any]] = {}
    for row in identities:
        by_page[str(row["page_uid"])] = dict(row)
    out: list[dict[str, Any]] = []
    for row in rows:
        page_uid = str(row["page_uid"])
        out.append(
            {
                "page_uid": page_uid,
                "page_index": int(row["page_index"]),
                "rel_path": row["rel_path"],
                "identity": by_page.get(page_uid),
            }
        )
    return out


def _project_numbers(db: Any, run_id: str) -> dict[str, str]:
    """Printed title-block project numbers with proven native authority.

    This is an additional scope guard for a folder that accidentally mixes two
    projects sharing a drawing-number series. When a project number is printed on
    both sides, a mismatch refuses the correspondence; when it is absent, the
    drawing series remains the only scope (the real architectural set does not
    print a mapped project-number field).

    ``titleblock_fields.method`` is the extraction slot, not the evidence
    origin, so a field is used only when the identity evidence records a native
    origin for that exact field. OCR/fused values are never project authority.
    """

    try:
        rows = db.conn.execute(
            "SELECT page_uid, field_key, field_value FROM titleblock_fields "
            "WHERE run_id = ? AND field_key IN "
            "('project_number', 'project_no', 'project')",
            (run_id,),
        ).fetchall()
    except Exception:
        return {}
    try:
        identity_rows = db.conn.execute(
            "SELECT page_uid, evidence_json FROM drawing_identities WHERE run_id = ?",
            (run_id,),
        ).fetchall()
    except Exception:
        identity_rows = []
    origins_by_page: dict[str, dict[str, str]] = {}
    for row in identity_rows:
        try:
            evidence = json.loads(row["evidence_json"] or "{}")
        except (TypeError, ValueError):
            continue
        raw = (
            evidence.get("titleblock_field_origins")
            if isinstance(evidence, Mapping)
            else None
        )
        if not isinstance(raw, Mapping):
            continue
        origins_by_page[str(row["page_uid"])] = {
            str(key): str(value).strip().lower() for key, value in raw.items()
        }
    values_by_page: dict[str, dict[str, str]] = {}
    for row in rows:
        value = str(row["field_value"] or "").strip()
        if not value:
            continue
        values_by_page.setdefault(str(row["page_uid"]), {})[
            str(row["field_key"])
        ] = value
    out: dict[str, str] = {}
    for page_uid, values in values_by_page.items():
        origins = origins_by_page.get(page_uid) or {}
        for key in ("project_number", "project_no", "project"):
            if key in values and origins.get(key) == "native":
                out[page_uid] = values[key]
                break
    return out


def _bump(counts: dict[str, int], reason: str, amount: int = 1) -> None:
    counts[reason] = counts.get(reason, 0) + amount


def detect_opening_schedule(db: Any, run_id: str) -> OpeningScheduleResult:
    """Discover the project's door/window schedules and referenced opening types."""

    result = OpeningScheduleResult()
    rows = _page_rows(db, run_id)
    if not rows:
        return result
    mark_pages = _pages_with_marks(db, run_id)
    projects = _project_numbers(db, run_id)
    result.project_by_page = dict(projects)

    # ------------------------------------------------------------------
    # Stage 1 — positively identified door/window schedule pages.
    # ------------------------------------------------------------------
    schedule_by_page: dict[str, SchedulePage] = {}
    for row in rows:
        if row["page_uid"] not in mark_pages:
            continue
        identity = row["identity"]
        title = _title_of(identity)
        if not _is_schedule_title(title):
            continue
        tokens = _marks_on_page(
            db, row["page_uid"], identity, row["rel_path"], row["page_index"]
        )
        distinct = sorted({token.mark for token in tokens})
        if len(distinct) < 2:
            _bump(result.refused, REFUSAL_SCHEDULE_NO_MARKS)
            continue
        identifier = identity.get("full_identifier") if identity else None
        if not identifier:
            _bump(result.refused, REFUSAL_SCHEDULE_NO_DRAWING_ID)
            continue
        source = str(identity.get("identifier_source") or "").strip().lower()
        if source == "filename_only":
            _bump(result.refused, REFUSAL_SCHEDULE_FILENAME_ONLY)
            continue
        families = tuple(
            sorted({token.family for token in tokens})
        )
        schedule_by_page[row["page_uid"]] = SchedulePage(
            page_uid=row["page_uid"],
            rel_path=row["rel_path"],
            page_index=row["page_index"],
            drawing_identifier=str(identifier),
            series=_series(identifier),
            title=str(title) if title else None,
            defined_marks=tuple(distinct),
            families=families,
            marks=tuple(tokens),
            project_number=projects.get(row["page_uid"]),
        )

    result.schedule_pages = [
        schedule_by_page[uid] for uid in sorted(schedule_by_page)
    ]

    # Union of definitions per scope key. The key is the printed drawing-number
    # series (``13-16`` -> ``13``, ``A-16`` -> ``A``) **plus** the printed
    # title-block project number when the producer prints one. A folder that
    # mixes two projects sharing a series must not let one project's schedule
    # define the other project's opening types.
    defined_by_scope: dict[tuple[str, str | None], set[str]] = {}
    families_by_scope: dict[tuple[str, str | None], set[str]] = {}
    for schedule in result.schedule_pages:
        if not schedule.series:
            continue
        key = (schedule.series, schedule.project_number)
        defined_by_scope.setdefault(key, set()).update(schedule.defined_marks)
        families_by_scope.setdefault(key, set()).update(schedule.families)

    series_projects: dict[str, set[str | None]] = {}
    for schedule in result.schedule_pages:
        if schedule.series:
            series_projects.setdefault(schedule.series, set()).add(
                schedule.project_number
            )

    if not result.schedule_pages:
        return result

    # ------------------------------------------------------------------
    # Stage 2 — opening type references on architectural plans/elevations.
    # ------------------------------------------------------------------
    schedule_page_uids = set(schedule_by_page)
    for row in rows:
        page_uid = row["page_uid"]
        if page_uid not in mark_pages:
            continue
        identity = row["identity"]
        tokens = _marks_on_page(
            db, page_uid, identity, row["rel_path"], row["page_index"]
        )
        if not tokens:
            continue
        result.pages_examined += 1
        if page_uid in schedule_page_uids:
            # The schedule's own symbol drawings are definitions, not uses.
            continue
        title = _title_of(identity)
        discipline = identity.get("discipline") if identity else None
        identifier = identity.get("full_identifier") if identity else None
        series = _series(identifier)
        source = str(identity.get("identifier_source") or "").strip().lower()

        project = projects.get(page_uid)
        screen: set[str] | None = None
        families: set[str] = set()
        exclusion: str | None = None
        if not _is_architectural_view(title):
            exclusion = REFUSAL_OCCURRENCE_NOT_VIEW
        elif _is_non_architectural(title, discipline):
            exclusion = REFUSAL_OCCURRENCE_NON_ARCH
        elif not identifier:
            exclusion = REFUSAL_OCCURRENCE_NO_DRAWING_ID
        elif source == "filename_only":
            exclusion = REFUSAL_OCCURRENCE_FILENAME_ONLY
        elif series is None:
            exclusion = REFUSAL_OCCURRENCE_NO_SERIES
        else:
            # Prefer the exact (series, printed project) scope, then a schedule
            # in the same series that prints no project number. Never borrow a
            # schedule that belongs to a *different* printed project.
            exact = (series, project)
            fallback = (series, None)
            if exact in defined_by_scope:
                screen = defined_by_scope[exact]
                families = families_by_scope.get(exact, set())
            elif fallback in defined_by_scope:
                screen = defined_by_scope[fallback]
                families = families_by_scope.get(fallback, set())
            elif project is not None and any(
                candidate is not None and candidate != project
                for candidate in series_projects.get(series, set())
            ):
                exclusion = REFUSAL_OCCURRENCE_DIFFERENT_PROJECT
            else:
                exclusion = REFUSAL_OCCURRENCE_NO_SCHEDULE
        if exclusion is not None:
            _bump(result.refused, exclusion)
            result.excluded_pages.append(
                {
                    "reason": exclusion,
                    "page_uid": page_uid,
                    "rel_path": row["rel_path"],
                    "page_index": row["page_index"],
                    "drawing_identifier": identifier,
                    "project_number": project,
                    "marks": sorted({token.mark for token in tokens}),
                }
            )
            continue

        assert series is not None
        defined = screen if screen is not None else set()
        checked = False
        for token in tokens:
            if token.family not in families:
                # No schedule in this series defines this family; the family is
                # simply not covered. That is a limitation, not a finding.
                _bump(result.refused, REFUSAL_FAMILY_NOT_SCHEDULED)
                continue
            checked = True
            result.occurrences.append(token)
            if token.mark not in defined:
                result.undefined.append(token)
        if checked:
            result.pages_applicable += 1

    # Deterministic order for fingerprints, coverage and reports.
    result.occurrences.sort(
        key=lambda t: (t.rel_path or "", t.page_index or 0, t.mark, t.y0 or 0, t.x0 or 0)
    )
    result.undefined.sort(
        key=lambda t: (t.rel_path or "", t.page_index or 0, t.mark, t.y0 or 0, t.x0 or 0)
    )
    return result


def candidate_pages(db: Any, run_id: str) -> tuple[str, ...]:
    """Pages that carry a native door/window type mark (plan selection only).

    This is the adaptive planner's cheap candidate set. It is advisory: the rule
    re-reads every page and applies its own schedule/view/series gates. It never
    treats this selection as evidence.
    """

    return tuple(sorted(_pages_with_marks(db, run_id)))


# ---------------------------------------------------------------------------
# Coverage projection
# ---------------------------------------------------------------------------


def _table_exists(db: Any, name: str) -> bool:
    try:
        row = db.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
        ).fetchone()
        return row is not None
    except Exception:
        return False


def summarise_for_coverage(db: Any, run_id: str) -> dict[str, Any]:
    """Project the latest persisted R-J3 evaluation for the review contract."""

    if not _table_exists(db, "detection_runs") or not _table_exists(
        db, "rule_evaluations"
    ):
        return {}
    detection = db.conn.execute(
        """
        SELECT re.detection_id
        FROM rule_evaluations re
        JOIN detection_runs dr ON dr.detection_id = re.detection_id
        WHERE dr.run_id = ? AND re.rule_id = ?
        ORDER BY re.rowid DESC
        LIMIT 1
        """,
        (run_id, OPENING_SCHEDULE_RULE_ID),
    ).fetchone()
    if detection is None:
        return {}
    rows = db.conn.execute(
        "SELECT scope_kind, scope_key, outcome, records_examined, "
        "records_applicable, details_json FROM rule_evaluations "
        "WHERE detection_id = ? AND rule_id = ?",
        (str(detection["detection_id"]), OPENING_SCHEDULE_RULE_ID),
    ).fetchall()
    if not rows:
        return {}

    import json

    def _details(row: Any) -> Mapping[str, Any]:
        raw = row["details_json"]
        if not raw:
            return {}
        try:
            value = json.loads(raw)
        except (TypeError, ValueError):
            return {}
        return value if isinstance(value, Mapping) else {}

    pages_evaluated = 0
    pages_applicable = 0
    schedule_pages = 0
    types_defined = 0
    occurrences = 0
    consistent = 0
    inconsistent = 0
    excluded = 0
    refused: dict[str, int] = {}
    series: list[str] = []
    run_details: Mapping[str, Any] | None = None
    for row in rows:
        details = _details(row)
        if str(row["scope_kind"]) == "run":
            run_details = details
            continue
        if str(row["scope_kind"]) != "drawing":
            continue
        pages_evaluated += 1
        if int(row["records_applicable"] or 0):
            pages_applicable += 1
        schedule_pages += int(details.get("schedule_pages") or 0)
        types_defined += int(details.get("types_defined") or 0)
        occurrences += int(details.get("occurrences") or 0)
        consistent += int(details.get("consistent") or 0)
        inconsistent += int(details.get("inconsistent") or 0)

    # The run-scope evaluation is the authoritative aggregate for exclusions and
    # refusals (a page excluded by a role/series gate never gets a drawing
    # evaluation). Use it when present, so coverage never under-reports them.
    if run_details is not None:
        schedule_pages = int(run_details.get("schedule_pages") or schedule_pages)
        types_defined = int(run_details.get("types_defined") or types_defined)
        occurrences = int(run_details.get("occurrences") or occurrences)
        consistent = int(run_details.get("consistent") or consistent)
        inconsistent = int(run_details.get("inconsistent") or inconsistent)
        excluded = int(run_details.get("excluded_pages") or 0)
        for reason, count in (run_details.get("refused_counts") or {}).items():
            refused[str(reason)] = refused.get(str(reason), 0) + int(count or 0)
        for value in run_details.get("drawing_series") or []:
            if value and value not in series:
                series.append(str(value))

    if not pages_evaluated:
        return {}
    status = STATUS_COMPLETED
    if not occurrences:
        status = (
            STATUS_PARTIAL
            if (schedule_pages or refused or excluded)
            else STATUS_NOT_APPLICABLE
        )
    return {
        "version": OPENING_SCHEDULE_VERSION,
        "authority": OPENING_SCHEDULE_AUTHORITY,
        "status": status,
        "pages_evaluated": pages_evaluated,
        "pages_applicable": pages_applicable,
        "schedule_pages": schedule_pages,
        "types_defined": types_defined,
        "occurrences": occurrences,
        "completed_checks": occurrences,
        "consistent": consistent,
        "inconsistent": inconsistent,
        "excluded_pages": excluded,
        "drawing_series": sorted(series),
        "refused_candidates": dict(sorted(refused.items())),
        "explanation_is": (
            "Hurða- og gluggategundir eru skilgreindar á sérstakri hurða- og "
            "gluggateikningu (prentað merki og teikningsnúmer). Hvert prentað "
            "opnunartákn á grunnmynd, útliti eða sniði í sama teikningaseríu er "
            "borið saman við skráðar tegundir eingöngu eftir merkinu, ekki eftir "
            "því hvort mæld gildi séu jöfn. Merki sem vantar í skráninguna er "
            "rannsóknarathugun um skráningarvöntun, ekki staðfest hönnunarvilla "
            "og ekki fullyrðing um eina líkamlega hurð eða glugga."
        ),
    }


# ---------------------------------------------------------------------------
# Rule
# ---------------------------------------------------------------------------


def _refusal_phrase(counts: Mapping[str, int]) -> str:
    labels = {
        REFUSAL_SCHEDULE_NO_MARKS: "schedule title had fewer than two type marks",
        REFUSAL_SCHEDULE_NO_DRAWING_ID: "schedule has no printed drawing number",
        REFUSAL_SCHEDULE_FILENAME_ONLY: "schedule identity is filename-only",
        REFUSAL_OCCURRENCE_NOT_VIEW: "page is not an architectural view",
        REFUSAL_OCCURRENCE_NON_ARCH: "page is a non-architectural discipline",
        REFUSAL_OCCURRENCE_NO_DRAWING_ID: "page has no printed drawing number",
        REFUSAL_OCCURRENCE_FILENAME_ONLY: "page identity is filename-only",
        REFUSAL_OCCURRENCE_NO_SERIES: "page has no drawing-number series",
        REFUSAL_OCCURRENCE_NO_SCHEDULE: "no schedule for the page series",
        REFUSAL_OCCURRENCE_DIFFERENT_PROJECT: "page prints a different project number",
        REFUSAL_FAMILY_NOT_SCHEDULED: "opening family is not scheduled",
    }
    return "; ".join(
        f"{count} x {labels.get(reason, reason)}"
        for reason, count in sorted(counts.items())
    )


class OpeningScheduleCoverage(Rule):
    """R-J3 — referenced door/window type is not defined by the schedule."""

    rule_id = OPENING_SCHEDULE_RULE_ID
    rule_version = OPENING_SCHEDULE_VERSION
    category = OPENING_SCHEDULE_CATEGORY
    title_is = "Opnunartákn vísar í tegund sem hurða- og gluggateikning skilgreinir ekki"
    description_is = (
        "Ber saman prentuð opnunartákn (H fyrir hurðir, G fyrir glugga) á "
        "grunnmyndum, útlits- og sniðteikningum við tegundir sem sérstök "
        "hurða- og gluggateikning skráir í sama teikningaseríu. Samsvörunin "
        "byggir eingöngu á prentuðu merki og teikningsnúmeri, ekki á jöfnum "
        "mældum gildum. Merki sem vantar í skráninguna er vélræn ábending um "
        "skráningarvöntun, ekki staðfest hönnunarvilla."
    )
    default_severity = SEV_INQUIRY
    requires = ("text_spans", "drawing_identities")

    def evaluate(self, ctx: RuleContext) -> RuleResult:
        result = RuleResult(self.rule_id, self.rule_version)
        try:
            detection = detect_opening_schedule(ctx.db, ctx.run_id)
        except Exception as exc:  # fail closed; never a fabricated finding
            result.add_eval(
                "run",
                ctx.run_id,
                EVAL_NOT_APPLICABLE,
                examined=0,
                applicable=0,
                reason=(
                    "opening-schedule evidence could not be read: "
                    f"{type(exc).__name__}"
                ),
            )
            return result

        schedules_by_page = {item.page_uid: item for item in detection.schedule_pages}
        undefined_by_page = detection.undefined_by_page()
        occurrences_by_page: dict[str, int] = {}
        for token in detection.occurrences:
            occurrences_by_page[token.page_uid] = (
                occurrences_by_page.get(token.page_uid, 0) + 1
            )

        drawing_series = sorted(
            {
                item.series
                for item in detection.schedule_pages
                if item.series
            }
        )

        for page_uid in sorted(ctx.page_index_by_page):
            schedule = schedules_by_page.get(page_uid)
            undefined = undefined_by_page.get(page_uid, [])
            occurrences = int(occurrences_by_page.get(page_uid, 0))
            details = {
                "schedule_pages": 1 if schedule else 0,
                "types_defined": len(schedule.defined_marks) if schedule else 0,
                "occurrences": occurrences,
                "consistent": occurrences - len(undefined),
                "inconsistent": len(undefined),
                "excluded_pages": 0,
                "refused_counts": {},
                "drawing_series": drawing_series,
                "opening_schedule_version": detection.version,
            }
            if schedule is not None:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CLEAN,
                    examined=len(schedule.marks),
                    applicable=1,
                    reason=(
                        f"door/window schedule {schedule.drawing_identifier} "
                        f"defines {len(schedule.defined_marks)} type mark(s)"
                    ),
                    details=details,
                )
                continue
            if undefined:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CANDIDATE,
                    examined=occurrences,
                    applicable=1,
                    reason=(
                        f"{len(undefined)} referenced opening type(s) are not "
                        "defined by the project's door/window schedule"
                    ),
                    details=details,
                )
                for token in undefined:
                    result.candidates.append(self._candidate(ctx, token, detection))
                continue
            if occurrences:
                result.add_eval(
                    "drawing",
                    page_uid,
                    EVAL_CLEAN,
                    examined=occurrences,
                    applicable=1,
                    reason=(
                        "all referenced opening types are defined by the "
                        "project's door/window schedule"
                    ),
                    details=details,
                )
                continue
            result.add_eval(
                "drawing",
                page_uid,
                EVAL_NOT_APPLICABLE,
                examined=0,
                applicable=0,
                reason="no admitted door/window type mark on this page",
                details=details,
            )

        # Record pages excluded by the discipline/view/series gates once, on the
        # run scope, so coverage can explain them without attributing them to a
        # page evaluation that never ran.
        excluded_by_reason: dict[str, int] = {}
        for item in detection.excluded_pages:
            reason = str(item.get("reason") or "")
            excluded_by_reason[reason] = excluded_by_reason.get(reason, 0) + 1

        run_details = {
            "schedule_pages": len(detection.schedule_pages),
            "types_defined": len(detection.defined_marks),
            "occurrences": len(detection.occurrences),
            "consistent": detection.consistent,
            "inconsistent": detection.inconsistent,
            "excluded_pages": len(detection.excluded_pages),
            "refused_counts": dict(sorted(detection.refused.items())),
            "drawing_series": drawing_series,
            "excluded_reasons": dict(sorted(excluded_by_reason.items())),
            "opening_schedule_version": detection.version,
        }
        if detection.inconsistent:
            outcome = EVAL_CANDIDATE
        elif detection.completed_checks:
            outcome = EVAL_CLEAN
        else:
            outcome = EVAL_NOT_APPLICABLE
        reason = (
            f"{len(detection.schedule_pages)} door/window schedule page(s) and "
            f"{len(detection.defined_marks)} defined type(s); "
            f"{detection.completed_checks} referenced type use(s) checked, "
            f"{detection.consistent} defined, {detection.inconsistent} not defined"
        )
        if detection.refused:
            reason += "; refusals: " + _refusal_phrase(detection.refused)
        result.add_eval(
            "run",
            ctx.run_id,
            outcome,
            examined=detection.completed_checks,
            applicable=detection.pages_applicable,
            reason=reason,
            details=run_details,
        )
        return result

    def _candidate(
        self,
        ctx: RuleContext,
        token: MarkToken,
        detection: OpeningScheduleResult,
    ) -> Any:
        token_project = detection.project_by_page.get(token.page_uid)
        same_series = [
            item
            for item in detection.schedule_pages
            if item.series == token.series
        ]
        if same_series:
            if token_project:
                exact = [
                    item
                    for item in same_series
                    if item.project_number == token_project
                ]
                if exact:
                    schedule = exact[0]
                else:
                    schedule = next(
                        (
                            item
                            for item in same_series
                            if item.project_number is None
                        ),
                        same_series[0],
                    )
            else:
                schedule = next(
                    (
                        item
                        for item in same_series
                        if item.project_number is None
                    ),
                    same_series[0],
                )
        else:
            schedule = (
                detection.schedule_pages[0] if detection.schedule_pages else None
            )
        schedule_page = schedule.page_uid if schedule else None
        schedule_id = schedule.drawing_identifier if schedule else None
        schedule_rel = ctx.rel_path(schedule_page)
        occurrence_rel = ctx.rel_path(token.page_uid)
        occurrence_id = ctx.drawing_id(token.page_uid) or token.drawing_identifier

        evidence: list[EvidenceRef] = [
            EvidenceRef(
                side="target",
                role="opening_type_reference",
                anchor_text=token.text or token.mark,
                page_uid=token.page_uid,
                rel_path=occurrence_rel,
                target_identifier=token.mark,
                x0=token.x0,
                y0=token.y0,
                x1=token.x1,
                y1=token.y1,
                note=(
                    f"printed opening type {token.mark} on an architectural "
                    f"plan/elevation in drawing series {token.series}"
                ),
                ordinal=0,
            )
        ]
        if schedule is not None:
            evidence.append(
                EvidenceRef(
                    side="source",
                    role="opening_schedule_title",
                    anchor_text=schedule.title or schedule.drawing_identifier,
                    page_uid=schedule.page_uid,
                    rel_path=schedule_rel,
                    target_identifier=schedule.drawing_identifier,
                    note=(
                        "door/window schedule defines "
                        + ", ".join(schedule.defined_marks[:24])
                        + ("..." if len(schedule.defined_marks) > 24 else "")
                    ),
                    ordinal=1,
                )
            )

        summary = (
            f"Á blaðinu {occurrence_id or occurrence_rel or token.page_uid} er "
            f"opnunartáknið {token.mark} notað, en hurða- og gluggateikningin "
            f"{schedule_id or schedule_rel or 'óþekkt'} skilgreinir það ekki."
        )
        detail = (
            f"Merkið {token.mark} ({token.family}) er prentað á arkitektúrteikningu "
            f"í teikningaseríunni {token.series}. Sérstök hurða- og "
            f"gluggateikning ({schedule_id or schedule_rel or 'óþekkt'}) skráir "
            "þær opnunartegundir sem verkefnið notar; merkið fannst ekki meðal "
            "þeirra. Samsvörunin byggir á prentuðu merki og teikningsnúmeri, ekki "
            "á jöfnum mældum gildum. Þetta er ábending um að merkið eða skráningu "
            "þess vanti; ekki er fullyrt að um hönnunarvillu sé að ræða, að merkið "
            "hafi aðra merkingu á þessari teikningu eða að um eina líkamlega hurð "
            "eða glugga sé að ræða."
        )
        return make_candidate(
            self,
            confidence=CONF_STRONG,
            severity=SEV_INQUIRY,
            title_is=self.title_is,
            summary_is=summary,
            detail_is=detail,
            reviewer_action_is=(
                "Berðu saman merkið á teikningunni og skráningu þess í hurða- og "
                "gluggateikningunni og staðfestu hvort merkið eða skráningin vantar."
            ),
            uncertainty_is=(
                "Merkið er túlkað sem opnunartegund út frá skráningarsíðunni. Ef "
                "merkið hefur aðra merkingu á þessari teikningu á athugunin ekki við."
            ),
            source_identifier=schedule_id or (schedule_rel if schedule else None),
            target_identifiers=[token.mark],
            comparison={
                "mark": token.mark,
                "family": token.family,
                "drawing_series": token.series,
                "occurrence_project_number": token_project,
                "schedule_project_number": (
                    schedule.project_number if schedule else None
                ),
                "schedule_drawing_identifier": schedule_id,
                "schedule_page_uid": schedule_page,
                "occurrence_page_uid": token.page_uid,
                "occurrence_drawing_identifier": occurrence_id,
                "defined_marks": list(schedule.defined_marks) if schedule else [],
                "authority": detection.authority,
                "physical_instance_identity": False,
                "printed_value_used_for_identity": False,
                "opening_schedule_version": detection.version,
            },
            fingerprint_seed=(
                "opening_schedule",
                token.series,
                token.mark,
                token.page_uid,
                round(token.x0, 2) if token.x0 is not None else None,
                round(token.y0, 2) if token.y0 is not None else None,
            ),
            group_key=stable_hash(
                "group",
                self.rule_id,
                token.series,
                token.mark,
                token_project or "",
                schedule.project_number if schedule else "",
            ),
            drawings=[
                ctx.drawing_ref("source", schedule_page, 0),
                ctx.drawing_ref("target", token.page_uid, 1),
            ],
            evidence=evidence,
        )


__all__ = [
    "OPENING_SCHEDULE_AUTHORITY",
    "OPENING_SCHEDULE_CATEGORY",
    "OPENING_SCHEDULE_RULE_ID",
    "OPENING_SCHEDULE_VERSION",
    "STATUS_COMPLETED",
    "STATUS_NOT_APPLICABLE",
    "STATUS_PARTIAL",
    "MarkToken",
    "OpeningScheduleCoverage",
    "OpeningScheduleResult",
    "SchedulePage",
    "candidate_pages",
    "detect_opening_schedule",
    "summarise_for_coverage",
]
