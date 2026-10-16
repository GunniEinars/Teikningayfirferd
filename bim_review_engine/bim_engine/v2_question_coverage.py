"""V2 Phase 9 — explicit per-question engineering coverage accounting (off by default).

Phase 9's remaining coverage gap (``PHASE9_LOCALIZED_VISUAL_INTELLIGENCE_REPORT.md``
§H/O) was that coverage was modelled only at *page / relationship / collection*
scope: a scope was complete when its coarse requirements were satisfied and no open
question was attached to it. That is correct as far as it goes, but it does not
*account for the actual engineering question*. A page can carry several independent
unresolved questions; evidence that answers one must not answer the others; a
localized crop must only satisfy the requirement its own source region and
observation support; and a weak, quarantined, or source-mismatched reading must
remain visibly unresolved.

This module is the **explicit per-question projection** that makes those rules
machine-checkable, built entirely from the *existing* contracts — the canonical
:class:`~bim_engine.drawing_model.CollectionModel` (its observations, questions and
source fingerprints) and the shipped
:class:`~bim_engine.evidence_envelope.EvidenceEnvelope` authority rules. It adds no
second question model, no scheduler, no provider and no store; it is a pure,
read-only *projection*. It is built for every V2 orchestrator run and the DEV
runtime, but it never overrides the coverage ledger: it only adds a fail-closed
audit, and it is deliberately excluded from the run's content fingerprint.

Two complementary projections are produced:

* **subject coverage** — for every observed engineering *subject* (a page-scoped
  claim at a source coordinate), whether a *trusted, source-bound* acquisition at the
  same coordinate resolves it, or it remains unresolved on weak/quarantined
  evidence. Same text at a *different* coordinate is a different subject and is never
  silently resolved (Phase 9 review finding A1-F1).
* **question coverage** — for every unresolved engineering question, the evidence
  kind(s)/level(s) that would genuinely address it, the subject binding, and the
  canonical evidence (if any) that addresses it. A broad *page-readability*
  requirement is deliberately distinguished from a *subject-specific* question: a
  whole-page read may close the former without granting page-wide completeness while
  a specific subject question remains open.

``QuestionCoverageLedger.complete`` is the fail-closed signal: it is ``True`` only
when every mandatory question is genuinely addressed by canonical evidence. It is
used (additively) by the orchestrator's ``engineering_complete`` so a run with an
unaddressed mandatory question can never be reported as a finished review.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .constants import (
    EVID_AI_SUPPORTED_CANDIDATE,
    EVID_VERIFIED_FACT,
    OBS_EVIDENCE_QUARANTINED,
)
from .evidence_envelope import (
    EvidenceEnvelope,
    materialize_allowed,
)
from .orchestration import (
    ADVISORY_QUESTION_ORIGINS,
    SCOPE_PAGE,
    SCOPE_RELATIONSHIP,
)

#: Version of the per-question coverage projection. Bump when the resolution rules
#: change materially: a ledger computed under a superseded scheme must not be
#: treated as equivalent to one under the current scheme.
#: 1.1.0 distinguishes **mandatory engineering requirements** from **advisory
#: model suggestions**: a ``model_requested_followup`` question is a model's own
#: suggestion that further inspection *might* help. It is preserved and visible,
#: but it is not an independently justified engineering requirement, so it never
#: blocks a review from being reported complete on its mandatory requirements
#: alone (this is the corrected question-backlog policy; see
#: ``REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md``).
V2_QUESTION_COVERAGE_VERSION = "1.1.0"

STATUS_RESOLVED = "resolved"
STATUS_UNRESOLVED = "unresolved"

#: Origins that are advisory model suggestions rather than independently
#: justified engineering requirements (the single source of truth is
#: :data:`bim_engine.orchestration.ADVISORY_QUESTION_ORIGINS`, shared with the
#: coarse coverage gate so both signals agree). They remain in the ledger (nothing
#: is discarded) and are reported separately; they are *not* mandatory blockers.
ADVISORY_ORIGINS = ADVISORY_QUESTION_ORIGINS

#: The evidence levels a *conclusive* visual read must reach to address a question.
#: A weak/quarantined reading (``uncertain_observation``/``unsupported_claim``) can
#: never do so.
VISUAL_READ_LEVELS = (EVID_VERIFIED_FACT, EVID_AI_SUPPORTED_CANDIDATE)

#: A localized reading's own coordinate must lie inside its crop, and the crop must
#: not cover the whole page, to address a subject (a whole-page render under a
#: localized label cannot).
_LOCALIZED_RENDER_KIND = "region"
#: Coordinate proximity (PDF points) within which two readings are the same subject.
#: Mirrors ``drawing_model._same_subject`` so the ledger and the derivation agree.
_SUBJECT_TOL_PT = 2.0


@dataclass(frozen=True)
class SubjectCoverage:
    """Whether one observed engineering subject is genuinely settled by evidence."""

    page_uid: str
    identity_key: str
    status: str
    trusted_acquisitions: int
    weak_acquisitions: int
    render_kinds: tuple[str, ...]
    addressing_evidence: tuple[str, ...]
    reason: str

    def to_dict(self) -> dict:
        return {
            "page_uid": self.page_uid,
            "identity_key": self.identity_key,
            "status": self.status,
            "trusted_acquisitions": self.trusted_acquisitions,
            "weak_acquisitions": self.weak_acquisitions,
            "render_kinds": list(self.render_kinds),
            "addressing_evidence": list(self.addressing_evidence),
            "reason": self.reason,
        }


@dataclass(frozen=True)
class QuestionCoverage:
    """The machine-checkable coverage of one engineering question."""

    question_id: str
    origin: str
    scope: str
    page_uid: str | None
    target_page_uid: str | None
    subject_key: str | None
    status: str
    mandatory: bool
    advisory: bool
    required_evidence_kinds: tuple[str, ...]
    required_evidence_levels: tuple[str, ...]
    addressing_evidence: tuple[str, ...]
    reason: str

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "origin": self.origin,
            "scope": self.scope,
            "page_uid": self.page_uid,
            "target_page_uid": self.target_page_uid,
            "subject_key": self.subject_key,
            "status": self.status,
            "mandatory": self.mandatory,
            "advisory": self.advisory,
            "required_evidence_kinds": list(self.required_evidence_kinds),
            "required_evidence_levels": list(self.required_evidence_levels),
            "addressing_evidence": list(self.addressing_evidence),
            "reason": self.reason,
        }


@dataclass(frozen=True)
class QuestionCoverageLedger:
    """The full per-question coverage accounting of one run."""

    coverage_version: str
    subjects: tuple[SubjectCoverage, ...] = ()
    questions: tuple[QuestionCoverage, ...] = ()

    @property
    def unresolved_mandatory(self) -> tuple[QuestionCoverage, ...]:
        return tuple(
            q for q in self.questions
            if q.mandatory and q.status != STATUS_RESOLVED
        )

    @property
    def unresolved_advisory(self) -> tuple[QuestionCoverage, ...]:
        """Advisory model suggestions that stay visible but do not block completeness.

        A ``model_requested_followup`` question is a model's own suggestion that
        further inspection might help; it is preserved here (never discarded) but it
        is explicitly *not* counted against ``complete``.
        """
        return tuple(
            q for q in self.questions
            if q.advisory and q.status != STATUS_RESOLVED
        )

    @property
    def resolved_but_open(self) -> tuple[QuestionCoverage, ...]:
        """Questions the ledger finds *addressed* while the derivation kept them open.

        The ledger is built only from the derived **open** questions, so a question
        it finds genuinely addressed is a coverage inconsistency: the derivation kept
        a question open that its own canonical evidence settles. It must fail closed
        rather than let a scope report complete (belt-and-braces over the derivation).
        """
        return tuple(q for q in self.questions if q.status == STATUS_RESOLVED)

    @property
    def complete(self) -> bool:
        """True when no mandatory question is unaddressed and none is inconsistent.

        Because the ledger is built from the derived *open* questions, in the normal
        case this reduces to "there is no open mandatory engineering question" — i.e.
        every mandatory question the derivation raised is genuinely resolved.
        """
        return not self.unresolved_mandatory and not self.resolved_but_open

    def to_dict(self) -> dict:
        return {
            "coverage_version": self.coverage_version,
            "subjects": [s.to_dict() for s in self.subjects],
            "questions": [q.to_dict() for q in self.questions],
            "unresolved_mandatory": len(self.unresolved_mandatory),
            "unresolved_advisory": len(self.unresolved_advisory),
            "resolved_but_open": len(self.resolved_but_open),
            "complete": self.complete,
        }


# ---------------------------------------------------------------------------
# Observation-level helpers (coordinate-aware; mirror the derivation)
# ---------------------------------------------------------------------------


def _trusted(status: str, source_ok: bool) -> bool:
    from .drawing_model import _OBSERVATION_TRUSTED  # single source of truth

    return source_ok and str(status or "") in _OBSERVATION_TRUSTED


def _observation_source_bound(page_sha: str | None, obs: Any) -> bool:
    from .drawing_model import observation_source_bound

    return observation_source_bound(page_sha, obs)


def _acquisition(obs: Any) -> Mapping[str, Any]:
    acquisition = getattr(obs, "acquisition", None)
    return acquisition if isinstance(acquisition, Mapping) else {}


def _render_kind(obs: Any) -> str:
    return str(_acquisition(obs).get("render_kind") or "")


def _coords(obs: Any) -> tuple[float | None, float | None]:
    return getattr(obs, "pdf_x", None), getattr(obs, "pdf_y", None)


def _same_coordinate(a: Any, b: Any, *, tol: float = _SUBJECT_TOL_PT) -> bool:
    """Whether two observations are readings of the same subject coordinate.

    Mirrors ``drawing_model._same_subject``: two readings with no coordinates are the
    same subject; a missing coordinate is never treated as the same as a present one;
    otherwise the coordinates must be within ``tol`` PDF points.
    """
    ax, ay = _coords(a)
    bx, by = _coords(b)
    if ax is None and bx is None and ay is None and by is None:
        return True
    if ax is None or bx is None:
        return False
    return abs(float(ax) - float(bx)) <= tol and abs(float(ay or 0.0) - float(by or 0.0)) <= tol


def _page_bounds(drawing: Any) -> tuple[float, float, float, float] | None:
    frame = getattr(drawing, "frame", None)
    if frame is None:
        return None
    try:
        x0 = frame.crop_x0 if frame.crop_x0 is not None else 0.0
        y0 = frame.crop_y0 if frame.crop_y0 is not None else 0.0
        x1 = frame.crop_x1 if frame.crop_x1 is not None else frame.width_pt
        y1 = frame.crop_y1 if frame.crop_y1 is not None else frame.height_pt
        return (float(x0), float(y0), float(x1), float(y1))
    except (TypeError, AttributeError):  # pragma: no cover - defensive
        return None


def _localized_contained(
    obs: Any, bounds: tuple[float, float, float, float] | None, *, tol: float = 1.0
) -> bool:
    """Whether a localized reading is a genuine, bounded, contained crop reading.

    Requires crop geometry, the reading's source coordinate inside the crop, and the
    crop to be a *strict sub-region* of the page (a whole-page render under a
    localized label is not localized proof).
    """
    acquisition = _acquisition(obs)
    x0, y0, x1, y1 = (
        acquisition.get("crop_x0"), acquisition.get("crop_y0"),
        acquisition.get("crop_x1"), acquisition.get("crop_y1"),
    )
    if None in (x0, y0, x1, y1):
        return False
    x, y = _coords(obs)
    if x is None or y is None:
        return False
    if not ((float(x0) - tol) <= float(x) <= (float(x1) + tol)
            and (float(y0) - tol) <= float(y) <= (float(y1) + tol)):
        return False
    if bounds is not None and all(
        abs(float(v) - float(b)) <= 0.5
        for v, b in zip((x0, y0, x1, y1), bounds)
    ):
        return False  # the crop equals the page: not localized
    return True


def _trusted_observation(
    obs: Any, source_ok: bool, bounds: tuple[float, float, float, float] | None
) -> bool:
    if getattr(obs, "evidence_level", None) == OBS_EVIDENCE_QUARANTINED:
        return False  # a quarantined reading is never trusted (matches the derivation)
    if not _trusted(getattr(obs, "validation_status", ""), source_ok):
        return False
    if _render_kind(obs) == _LOCALIZED_RENDER_KIND:
        return _localized_contained(obs, bounds)
    return True


def _obs_id(obs: Any) -> str:
    value = getattr(obs, "observation_id", None)
    if value is not None:
        return f"observation:{value}"
    return f"observation:{getattr(obs, 'identity_key', '') or ''}"


def subject_coverage(collection: Any) -> tuple[SubjectCoverage, ...]:
    """Per-subject resolution: trusted, source-bound evidence vs weak evidence.

    A *subject* is one page-scoped claim (page + identity key) grouped by its
    observed coordinates. A weak reading is resolved only by a trusted, source-bound
    acquisition **at the same coordinate**; otherwise it stays unresolved. A subject
    with any unresolved weak reading is unresolved — a weak/quarantined or
    source-mismatched read is never silently settled by a stronger read elsewhere.
    """
    out: list[SubjectCoverage] = []
    for drawing in getattr(collection, "drawings", ()) or ():
        page_sha = getattr(drawing, "source_file_sha256", None)
        bounds = _page_bounds(drawing)
        by_key: dict[str, list[Any]] = {}
        for obs in getattr(drawing, "observations", ()) or ():
            by_key.setdefault(str(getattr(obs, "identity_key", "") or ""), []).append(obs)
        for identity in sorted(by_key):
            members = by_key[identity]
            render_kinds = {_render_kind(o) for o in members if _render_kind(o)}
            trusted_members = [
                o for o in members
                if _trusted_observation(
                    o, _observation_source_bound(page_sha, o), bounds
                )
            ]
            unresolved_weak = [
                o for o in members
                if o not in trusted_members
                and not any(_same_coordinate(o, t) for t in trusted_members)
            ]
            status = STATUS_RESOLVED if not unresolved_weak else STATUS_UNRESOLVED
            reason = (
                "every reading of this subject is trusted, source-bound and "
                "resolved at its own coordinate"
                if status == STATUS_RESOLVED
                else (
                    "a weak/quarantined (or source-mismatched) reading of this "
                    "subject is not resolved by a trusted read at the same "
                    "coordinate; it stays visible and unresolved"
                )
            )
            out.append(
                SubjectCoverage(
                    page_uid=str(getattr(drawing, "page_uid", "") or ""),
                    identity_key=identity,
                    status=status,
                    trusted_acquisitions=len(trusted_members),
                    weak_acquisitions=len(unresolved_weak),
                    render_kinds=tuple(sorted(render_kinds)),
                    addressing_evidence=tuple(sorted(_obs_id(t) for t in trusted_members)),
                    reason=reason,
                )
            )
    return tuple(out)


def _required_for(origin: str, *, page_uid: str | None, subject_key: str | None) -> tuple[
    str, tuple[str, ...], tuple[str, ...], bool, bool
]:
    """``(scope, kinds, levels, mandatory, subject_specific)`` for one origin."""
    if origin == "native_evidence_incomplete":
        # A page-readability requirement is a *broad* requirement, deliberately not
        # subject-specific: it is closed by a conclusive read of the page.
        return (SCOPE_PAGE, ("visual_observation",), VISUAL_READ_LEVELS, True, False)
    if origin == "low_trust_observation":
        # A specific reading question is closed only by a trusted, source-bound,
        # source-region-contained read of that exact subject.
        return (SCOPE_PAGE, ("visual_observation",), VISUAL_READ_LEVELS, True, True)
    if origin == "relationship_unresolved":
        # A cross-drawing relationship question is relationship-scoped; only the
        # underlying resolved edge (never a visual read) closes it.
        return (SCOPE_RELATIONSHIP, (), (), True, False)
    # Every other question is a native/accounting or necessity question: no paid
    # read addresses it, so it remains unresolved until the underlying native
    # evidence (a resolved edge, a complete projection, an established necessity)
    # appears. It is still mandatory.
    return (SCOPE_PAGE, (), (), True, False)


def _envelope_addresses(
    env: EvidenceEnvelope,
    *,
    kinds: tuple[str, ...],
    levels: tuple[str, ...],
    page_uid: str | None,
    target_page_uid: str | None,
    scope: str,
    page_sha: str | None,
) -> bool:
    """Whether one canonical envelope genuinely addresses a *broad* question."""
    if not materialize_allowed(env):
        return False
    if env.evidence_kind not in kinds:
        return False
    if levels and env.evidence_level not in levels:
        return False
    if scope == SCOPE_RELATIONSHIP:
        allowed = {p for p in (page_uid, target_page_uid) if p}
        if allowed and env.page_uid not in allowed:
            return False
    elif page_uid and env.page_uid != page_uid:
        return False
    # A reading acquired from a different source revision is not evidence about the
    # current source: never let it close a question.
    if page_sha and env.source_file_sha256 and str(env.source_file_sha256) != str(page_sha):
        return False
    return True


def question_coverage(
    collection: Any,
    questions: Sequence[Mapping[str, Any]],
    *,
    index: Mapping[str, EvidenceEnvelope] | None = None,
) -> tuple[QuestionCoverage, ...]:
    """Per-question coverage, resolved against canonical evidence (fail closed).

    A question is ``resolved`` only when canonical evidence genuinely addresses it:

    * a broad page-readability question is closed by a conclusive, source-bound
      visual read of the page;
    * a subject-specific question is closed only when the *subject itself* is
      resolved (a trusted, source-bound, source-region-contained read at the same
      coordinate) — never by an order-dependent choice of anchor, by a broad page
      read, or by a crop of another region;
    * a native/accounting question is never closed by a visual read.
    """
    drawings = {
        str(getattr(d, "page_uid", "") or ""): d
        for d in getattr(collection, "drawings", ()) or ()
    }
    subject_map = {s.identity_key: s for s in subject_coverage(collection)}
    envelopes = tuple((index or {}).values())
    if index is None:
        try:
            envelopes = collection.envelope_list()
        except Exception:  # pragma: no cover - defensive
            envelopes = ()
    out: list[QuestionCoverage] = []
    for question in questions:
        origin = str(question.get("origin") or "")
        page_uid = question.get("page_uid")
        subject_key = question.get("subject_key")
        target_page_uid = question.get("target_page_uid")
        scope, kinds, levels, mandatory, subject_specific = _required_for(
            origin, page_uid=str(page_uid) if page_uid else None,
            subject_key=str(subject_key) if subject_key else None,
        )
        # A model's own suggestion is advisory: preserved, visible, but never a
        # mandatory blocker. Only independently justified engineering requirements
        # (`additional_evidence_required`, page-readability, subject and
        # relationship questions) remain mandatory.
        advisory = origin in ADVISORY_ORIGINS
        if advisory:
            mandatory = False
        addressing: list[str] = []
        if subject_specific:
            subject = subject_map.get(str(subject_key) if subject_key else "")
            if subject is not None and subject.status == STATUS_RESOLVED:
                addressing.extend(subject.addressing_evidence)
        elif kinds:
            drawing = drawings.get(str(page_uid))
            page_sha = getattr(drawing, "source_file_sha256", None) if drawing else None
            for env in envelopes:
                if _envelope_addresses(
                    env, kinds=kinds, levels=levels,
                    page_uid=str(page_uid) if page_uid else None,
                    target_page_uid=str(target_page_uid) if target_page_uid else None,
                    scope=scope, page_sha=page_sha,
                ):
                    addressing.append(env.identity_key)
        status = STATUS_RESOLVED if addressing else STATUS_UNRESOLVED
        if not kinds:
            if origin == "dimensions_not_comparable":
                # A *reading* may inform this question and is authorized where
                # grounded, but a model observation is not canonical native
                # annotation evidence: only corrected/extended native dimension
                # evidence can close it. Closure is deliberately NOT a broad
                # visual-read match, so an unrelated trusted page read can never
                # silently flip this question to resolved (false completeness).
                reason = (
                    "the page's printed dimensions could not be individually resolved "
                    "to a comparable span; a bounded, grounded visual read may inform "
                    "the review, but only corrected/extended native annotation evidence "
                    "closes this question, never a visual read alone"
                )
            else:
                reason = (
                    "this is a native/accounting question; only the underlying native "
                    "evidence (a resolved relationship/reference, a complete projection) "
                    "resolves it, never a visual read"
                )
        elif addressing:
            reason = "canonical evidence genuinely addresses this question"
        elif subject_specific:
            reason = (
                "no trusted, source-bound, region-contained read of this exact subject "
                "(same text at the same coordinate) exists; the weak/quarantined "
                "reading stays visible and unresolved"
            )
        else:
            reason = (
                "no conclusive, source-bound visual read of this page exists, so the "
                "readability question stays unresolved"
            )
        out.append(
            QuestionCoverage(
                question_id=str(question.get("question_id") or ""),
                origin=origin,
                scope=scope,
                page_uid=str(page_uid) if page_uid else None,
                target_page_uid=target_page_uid,
                subject_key=str(subject_key) if subject_key else None,
                status=status,
                mandatory=mandatory,
                advisory=advisory,
                required_evidence_kinds=kinds,
                required_evidence_levels=levels,
                addressing_evidence=tuple(sorted(set(addressing))),
                reason=reason,
            )
        )
    out.sort(key=lambda q: q.question_id)
    return tuple(out)


def build_question_coverage_ledger(
    collection: Any,
    questions: Sequence[Mapping[str, Any]],
    *,
    index: Mapping[str, EvidenceEnvelope] | None = None,
) -> QuestionCoverageLedger:
    """Assemble the full per-question coverage accounting for one run."""
    return QuestionCoverageLedger(
        coverage_version=V2_QUESTION_COVERAGE_VERSION,
        subjects=subject_coverage(collection),
        questions=question_coverage(collection, questions, index=index),
    )


__all__ = [
    "V2_QUESTION_COVERAGE_VERSION",
    "STATUS_RESOLVED",
    "STATUS_UNRESOLVED",
    "VISUAL_READ_LEVELS",
    "SubjectCoverage",
    "QuestionCoverage",
    "QuestionCoverageLedger",
    "subject_coverage",
    "question_coverage",
    "build_question_coverage_ledger",
]
