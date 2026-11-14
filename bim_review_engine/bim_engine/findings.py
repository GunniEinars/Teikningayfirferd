"""Phase 3 discrepancy-detection framework: types, rule contract, fingerprints.

This module defines the *shape* of a finding and the contract every rule must
follow. It deliberately contains no project-specific detection logic (that lives
in :mod:`bim_engine.rules`) and no persistence SQL (that lives in
:mod:`bim_engine.findings_store`).

Key guarantees
--------------
* A finding is identified by a content-derived fingerprint, never by a
  sequential id. Re-running detection on unchanged data and an unchanged rule-set
  produces the same fingerprints.
* Evidence confidence and engineering severity are separate structured fields.
* Every finding can be traced back to exact source rows (reference / marker /
  anchor) with coordinates; nothing is synthesised.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from .index_store import stable_hash


# ---------------------------------------------------------------------------
# Icelandic phrasing helpers (deterministic templates, no translation service)
# ---------------------------------------------------------------------------


def join_is(items: Sequence[str]) -> str:
    """Join identifiers in Icelandic style: 'a, b og c'."""
    items = [str(i) for i in items if i]
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " og " + items[-1]


def page_ref(rel_path: str | None, page_index: int | None = None) -> str:
    name = rel_path or "óþekkt teikning"
    if page_index is None:
        return name
    return f"{name} (blað {page_index + 1})"


# ---------------------------------------------------------------------------
# Structured finding types
# ---------------------------------------------------------------------------


@dataclass
class DrawingRef:
    """A drawing that participates in a finding."""

    relation: str  # source | target | context
    page_uid: str | None
    drawing_identifier: str | None
    rel_path: str | None
    ordinal: int = 0


@dataclass
class EvidenceRef:
    """Exact source evidence backing one side of a comparison."""

    side: str
    role: str
    anchor_text: str
    page_uid: str | None = None
    rel_path: str | None = None
    block_no: int | None = None
    line_no: int | None = None
    span_no: int | None = None
    anchor_key: str | None = None
    reference_id: int | None = None
    marker_id: int | None = None
    target_identifier: str | None = None
    x0: float | None = None
    y0: float | None = None
    x1: float | None = None
    y1: float | None = None
    note: str | None = None
    ordinal: int = 0


@dataclass
class FindingCandidate:
    """A candidate discrepancy produced by one rule.

    ``fingerprint_seed`` must contain only *stable* content-derived tokens
    (page_uid, reference_key, marker identity, canonical identifiers). It must
    never contain autoincrement ids, so the fingerprint is identical regardless
    of the order pages were processed in.
    """

    rule_id: str
    rule_version: str
    category: str
    confidence: str
    severity: str
    title_is: str
    summary_is: str
    detail_is: str
    fingerprint_seed: tuple
    reviewer_action_is: str | None = None
    uncertainty_is: str | None = None
    source_identifier: str | None = None
    target_identifiers: list[str] = field(default_factory=list)
    comparison: dict = field(default_factory=dict)
    group_key: str | None = None
    drawings: list[DrawingRef] = field(default_factory=list)
    evidence: list[EvidenceRef] = field(default_factory=list)

    def fingerprint(self) -> str:
        # rule_id is part of identity; rule_version is deliberately excluded so a
        # rule revision does not discard a human review status for the same
        # logical issue. The row records the rule_version that last produced it.
        return stable_hash("finding", self.rule_id, *self.fingerprint_seed)


@dataclass
class RuleEvaluation:
    """One auditable rule-evaluation record for a scope."""

    scope_kind: str
    scope_key: str
    outcome: str
    records_examined: int = 0
    records_applicable: int = 0
    reason: str | None = None
    details: dict | None = None


@dataclass
class RuleResult:
    rule_id: str
    rule_version: str
    evaluations: list[RuleEvaluation] = field(default_factory=list)
    candidates: list[FindingCandidate] = field(default_factory=list)

    def add_eval(
        self,
        scope_kind: str,
        scope_key: str,
        outcome: str,
        *,
        examined: int = 0,
        applicable: int = 0,
        reason: str | None = None,
        details: dict | None = None,
    ) -> None:
        self.evaluations.append(
            RuleEvaluation(
                scope_kind=scope_kind,
                scope_key=scope_key,
                outcome=outcome,
                records_examined=examined,
                records_applicable=applicable,
                reason=reason,
                details=details,
            )
        )


# ---------------------------------------------------------------------------
# Detection context (populated by the controller, read-only for rules)
# ---------------------------------------------------------------------------


@dataclass
class RuleContext:
    db: Any
    store: Any
    run_id: str
    detection_id: str
    rule_set_version: str
    identities: list
    refs: list
    markers: list
    run_pages: list
    rel_path_by_page: dict
    page_index_by_page: dict
    identity_by_page: dict
    ref_by_id: dict
    marker_by_id: dict
    collection_prefixes: set
    canonical_arity: int
    manifest_fingerprint: str | None = None
    #: EV-9E: normalized printed project number per page, when the title block
    #: carried one. Rules use it only to scope a set-wide comparison; it is not
    #: a sheet identity and never replaces one.
    project_by_page: dict[str, str] = field(default_factory=dict)
    #: EV-9E: normalized printed project name/label per page. Used only when
    #: the numeric project field is absent or constant across the set.
    project_name_by_page: dict[str, str] = field(default_factory=dict)
    #: Adaptive Engine-1: the persisted evidence-driven plan for this detection
    #: pass. ``None`` when planning failed or the rule is evaluated directly.
    #: A rule must treat this as advisory selection, not as evidence; the rule's
    #: own fail-closed gates remain authoritative.
    adaptive_plan: Any = None

    # -- convenience lookups ------------------------------------------------
    def rel_path(self, page_uid: str | None) -> str | None:
        return self.rel_path_by_page.get(page_uid) if page_uid else None

    def page_index(self, page_uid: str | None) -> int | None:
        return self.page_index_by_page.get(page_uid) if page_uid else None

    def project_key(self, page_uid: str | None) -> str:
        """Normalized printed project number, or ``""`` when none was read."""
        return (self.project_by_page.get(page_uid) or "") if page_uid else ""

    def project_name_key(self, page_uid: str | None) -> str:
        """Normalized printed project name/label, or ``""``."""
        return (self.project_name_by_page.get(page_uid) or "") if page_uid else ""

    def drawing_id(self, page_uid: str | None) -> str | None:
        row = self.identity_by_page.get(page_uid) if page_uid else None
        return row["full_identifier"] if row else None

    def category(self, page_uid: str | None) -> str:
        """Title-block drawing category (e.g. 'Grunnmynd', 'Ásýnd veggja')."""
        row = self.identity_by_page.get(page_uid) if page_uid else None
        return (row["drawing_category"] or "") if row else ""

    def refs_for_page(self, page_uid: str) -> list:
        return [r for r in self.refs if r["page_uid"] == page_uid]

    def markers_for_page(self, page_uid: str) -> list:
        return [m for m in self.markers if m["page_uid"] == page_uid]

    # -- evidence builders --------------------------------------------------
    def reference_evidence(self, ref, side: str, role: str = "target") -> list[EvidenceRef]:
        """Build evidence records from a reference's stored anchors.

        Falls back to the reference's own bbox when no span anchors were stored,
        so every finding still carries a location and text.
        """
        anchors = self.store.get_anchors(self.run_id, "reference", ref["reference_key"])
        out: list[EvidenceRef] = []
        if anchors:
            for a in anchors:
                out.append(
                    EvidenceRef(
                        side=side,
                        role=role if a["role"] == "target" else f"{role}:{a['role']}",
                        anchor_text=a["anchor_text"],
                        page_uid=ref["page_uid"],
                        rel_path=self.rel_path(ref["page_uid"]),
                        block_no=a["block_no"],
                        line_no=a["line_no"],
                        span_no=a["span_no"],
                        anchor_key=a["anchor_key"],
                        reference_id=ref["reference_id"],
                        target_identifier=ref["normalized_identifier"],
                        x0=a["x0"],
                        y0=a["y0"],
                        x1=a["x1"],
                        y1=a["y1"],
                        ordinal=len(out),
                    )
                )
        if not out:
            out.append(
                EvidenceRef(
                    side=side,
                    role=role,
                    anchor_text=ref["raw_identifier"],
                    page_uid=ref["page_uid"],
                    rel_path=self.rel_path(ref["page_uid"]),
                    reference_id=ref["reference_id"],
                    target_identifier=ref["normalized_identifier"],
                    x0=ref["x0"],
                    y0=ref["y0"],
                    x1=ref["x1"],
                    y1=ref["y1"],
                    ordinal=0,
                )
            )
        return out

    def marker_evidence(self, marker, side: str) -> list[EvidenceRef]:
        anchors = self.store.get_anchors(self.run_id, "marker", marker["marker_key"])
        out: list[EvidenceRef] = []
        if anchors:
            for a in anchors:
                out.append(
                    EvidenceRef(
                        side=side,
                        role=f"marker:{a['role']}",
                        anchor_text=a["anchor_text"],
                        page_uid=marker["page_uid"],
                        rel_path=self.rel_path(marker["page_uid"]),
                        block_no=a["block_no"],
                        line_no=a["line_no"],
                        span_no=a["span_no"],
                        anchor_key=a["anchor_key"],
                        marker_id=marker["marker_id"],
                        target_identifier=marker["marker_label"],
                        x0=a["x0"],
                        y0=a["y0"],
                        x1=a["x1"],
                        y1=a["y1"],
                        ordinal=len(out),
                    )
                )
        if not out and marker["marker_label"]:
            out.append(
                EvidenceRef(
                    side=side,
                    role="marker",
                    anchor_text=marker["marker_label"],
                    page_uid=marker["page_uid"],
                    rel_path=self.rel_path(marker["page_uid"]),
                    marker_id=marker["marker_id"],
                    target_identifier=marker["marker_label"],
                    x0=marker["x0"],
                    y0=marker["y0"],
                    x1=marker["x1"],
                    y1=marker["y1"],
                    ordinal=0,
                )
            )
        return out

    def drawing_ref(
        self, relation: str, page_uid: str | None, ordinal: int = 0
    ) -> DrawingRef:
        return DrawingRef(
            relation=relation,
            page_uid=page_uid,
            drawing_identifier=self.drawing_id(page_uid),
            rel_path=self.rel_path(page_uid),
            ordinal=ordinal,
        )


# ---------------------------------------------------------------------------
# Rule contract
# ---------------------------------------------------------------------------


class Rule:
    """Base class for a deterministic detection rule.

    Subclasses declare stable identity and metadata and implement
    :meth:`evaluate`, returning a :class:`RuleResult`. Rules must be pure
    functions of the stored evidence: no wall-clock, no randomness, no network.
    """

    rule_id: str = ""
    rule_version: str = "3.0.0"
    category: str = ""
    title_is: str = ""
    description_is: str = ""
    default_severity: str = "inquiry"
    requires: tuple[str, ...] = ()

    def definition(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "rule_version": self.rule_version,
            "category": self.category,
            "title_is": self.title_is,
            "description_is": self.description_is,
            "default_severity": self.default_severity,
            "requires": list(self.requires),
        }

    def evaluate(self, ctx: RuleContext) -> RuleResult:  # pragma: no cover - abstract
        raise NotImplementedError


def make_candidate(rule: Rule, **kwargs: Any) -> FindingCandidate:
    """Construct a candidate with the rule's identity filled in."""
    kwargs.setdefault("category", rule.category)
    kwargs.setdefault("severity", rule.default_severity)
    kwargs.setdefault("rule_id", rule.rule_id)
    kwargs.setdefault("rule_version", rule.rule_version)
    return FindingCandidate(**kwargs)


__all__ = [
    "DrawingRef",
    "EvidenceRef",
    "FindingCandidate",
    "RuleEvaluation",
    "RuleResult",
    "RuleContext",
    "Rule",
    "make_candidate",
    "join_is",
    "page_ref",
]
