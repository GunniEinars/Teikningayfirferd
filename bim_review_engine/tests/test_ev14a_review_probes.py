"""EV-14A â€” independent adversarial review of the engine changes since 0.9.7.

Read-only review probes. During the review each confirmed defect was asserted
in its CORRECT behaviour and marked ``xfail(strict=True)``; EV-14F fixed the
defects, so the markers are gone and every test here is a plain passing test.
The remaining probes are regressions for claims that were attacked and held.

Synthetic data only. No production data, held-out family, network or provider.
"""

from __future__ import annotations

import dataclasses
import json
import os
import random
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from bim_engine import identity_guard
from bim_engine.analysis_coverage import build_coverage_summary
from bim_engine.constants import INDEX_RULE_VERSION, SCHEMA_VERSION
from bim_engine.detection import DetectionController
from bim_engine.dimension_chain_member import shadow_chain_member_contradictions
from bim_engine.duplicate_dimension import (
    OUTCOME_CONFLICTING,
    OUTCOME_NESTED,
    detect_duplicate_dimensions,
)
from bim_engine.findings_store import FindingsStore
from bim_engine.index_store import IndexStore
from bim_engine.indexing import IndexingController
from bim_engine.rules import ALL_RULES
from bim_engine.storage import Database
from tests._seed import seed_run, span, title_block_spans
from tests.test_references import SELF, _extract, _tb

MM_PER_PT = 25.4 / 72.0


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _page(rel_path, number, project="P1", disc="ARK", extra=()):
    return {
        "rel_path": rel_path,
        "spans": title_block_spans(number, project=project, disc=disc) + list(extra),
    }


def _prepare(cfg, db, pages, run_id):
    run_id, mapping = seed_run(db, pages, run_id=run_id, source_root="C:/ev14a")
    IndexingController(db, cfg).index_run(run_id)
    return run_id, mapping


def _findings(db, run_id, rule_id):
    return [f for f in FindingsStore(db).list_findings(run_id) if f["rule_id"] == rule_id]


def _page_group(cfg, db, pages, run_id):
    run_id, _mapping = _prepare(cfg, db, pages, run_id)
    return run_id


# ---------------------------------------------------------------------------
# F1 (S2): R-E1 reports the same wildcard page pair once per project group
# (fixed by EV-14F: two or more unread pages are reported once, unscoped)
# ---------------------------------------------------------------------------


def test_f1_re1_wildcard_pair_is_reported_once(make_config):
    """EV-14A F1 shape: two read projects plus two unread pages.

    Correct behaviour (EV-14F): the same wildcard page pair is one duplicate-
    sheet inquiry, not one per project group. The cost, accepted by the review,
    is that the two read-project pages are now reported in the same finding when
    two or more unread pages share the number; the finding is an inquiry-level
    warning and recall is the stated EV-9E-R1 priority.
    """

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [
            _page("a.pdf", "A-101", "P1"),
            _page("b.pdf", "A-101", "P2"),
            _page("w1.pdf", "A-101", ""),
            _page("w2.pdf", "A-101", ""),
        ]
        run_id, mapping = _prepare(cfg, db, pages, "run-ev14a-f1")
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        findings = _findings(db, run_id, "R-E1")
        wildcard_pair = {mapping["w1.pdf"], mapping["w2.pdf"]}
        pair_findings = []
        for finding in findings:
            comparison = json.loads(finding["comparison_json"] or "{}")
            if wildcard_pair <= set(comparison.get("pages") or []):
                pair_findings.append(comparison)
        assert len(pair_findings) == 1, (
            f"the same wildcard pair appeared in {len(pair_findings)} findings"
        )
        comparison = pair_findings[0]
        assert comparison.get("unknown_project_pages") == 2
        assert "project_scope" not in comparison
        # All four pages of the number are now in the single unscoped finding.
        assert len(comparison.get("pages") or []) == 4


def test_re1_all_unread_pages_of_one_number_are_reported_once(make_config):
    """Shape (a): every page of a number is unread across projects -> 1 finding."""

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _page_group(
            cfg,
            db,
            [
                _page("u1.pdf", "A-101", ""),
                _page("u2.pdf", "A-101", ""),
                _page("u3.pdf", "A-101", ""),
            ],
            "run-ev14a-f1-all-unread",
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        findings = _findings(db, run_id, "R-E1")
        assert len(findings) == 1
        comparison = json.loads(findings[0]["comparison_json"] or "{}")
        assert len(comparison.get("pages") or []) == 3
        assert "project_scope" not in comparison


def test_re1_one_unread_page_still_joins_each_project_group(make_config):
    """Shape (b): two read projects plus ONE unread page -> 2 findings (intended)."""

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _page_group(
            cfg,
            db,
            [
                _page("p1.pdf", "A-101", "P1"),
                _page("p2.pdf", "A-101", "P2"),
                _page("u.pdf", "A-101", ""),
            ],
            "run-ev14a-f1-one-unread",
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        findings = _findings(db, run_id, "R-E1")
        assert len(findings) == 2
        for finding in findings:
            comparison = json.loads(finding["comparison_json"] or "{}")
            assert comparison.get("unknown_project_pages") == 1
            assert comparison.get("project_scope") in {"P1", "P2"}
            assert len(comparison.get("pages") or []) == 2


def test_re1_one_read_project_plus_unread_pages_is_one_finding(make_config):
    """Shape (c): exactly one read project plus unread pages -> 1 finding."""

    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _page_group(
            cfg,
            db,
            [
                _page("p1a.pdf", "A-101", "P1"),
                _page("p1b.pdf", "A-101", "P1"),
                _page("u1.pdf", "A-101", ""),
                _page("u2.pdf", "A-101", ""),
            ],
            "run-ev14a-f1-one-project",
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        findings = _findings(db, run_id, "R-E1")
        assert len(findings) == 1
        comparison = json.loads(findings[0]["comparison_json"] or "{}")
        # One printed project cannot be split, so the group is already unscoped;
        # the rule does not invent a project reading for the unread pages.
        assert "project_scope" not in comparison
        assert len(comparison.get("pages") or []) == 4


#: Fingerprints computed with the PRE-CHANGE R-E1 3.3.1 code on this tree
#: (2026-11-15) before the EV-14F edit. ``rule_version`` is deliberately not part
#: of the fingerprint, so these must not change for findings whose scope decision
#: is unaffected by the two-unread rule.
_FROZEN_E1_FINGERPRINTS = {
    "unsplit_all_same_project": {
        "9e245849c5b8271794a47e794e678082a8a0dbb6042fd97e83e9eee47f406c89"
    },
    "split_zero_wildcards": {
        "b3f5b05f02d31e4cdf47840c2c1eac93d0ad51ae17ae1b61a36d24e6a39a9df9"
    },
    "split_one_wildcard": {
        "9936efc0cf3626d25b544aabbcf390d38e762ccbcb0f1fb3b7ad37f738d0ebf8",
        "b3f5b05f02d31e4cdf47840c2c1eac93d0ad51ae17ae1b61a36d24e6a39a9df9",
    },
}


def test_re1_unaffected_shapes_keep_their_frozen_fingerprints(make_config):
    """Invariance proof for EV-14F: unaffected scope decisions keep fingerprints."""

    cases = {
        "unsplit_all_same_project": [
            _page("a.pdf", "A-101", "P1"),
            _page("b.pdf", "A-101", "P1"),
        ],
        "split_zero_wildcards": [
            _page("p1a.pdf", "A-101", "P1"),
            _page("p1b.pdf", "A-101", "P1"),
            _page("p2a.pdf", "A-101", "P2"),
        ],
        "split_one_wildcard": [
            _page("p1.pdf", "A-101", "P1"),
            _page("p2.pdf", "A-101", "P2"),
            _page("u.pdf", "A-101", ""),
        ],
    }
    for name, pages in cases.items():
        cfg = make_config()
        with Database(cfg.db_path) as db:
            db.init_schema()
            run_id = _page_group(cfg, db, pages, f"run-ev14f-frozen-{name}")
            DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
            observed = {
                finding["finding_fingerprint"]
                for finding in _findings(db, run_id, "R-E1")
            }
            assert observed == _FROZEN_E1_FINGERPRINTS[name], name


# ---------------------------------------------------------------------------
# F2: R-I1 nested relation is inferred from the wrong annotation
# ---------------------------------------------------------------------------


def _duplicate_dimension_db(cfg, name, alternatives_a="[]", alternatives_b="[]"):
    db = Database(cfg.db_path)
    db.init_schema()
    run_id, mapping = seed_run(
        db,
        [{"rel_path": "p.pdf", "spans": title_block_spans("A-101", project="P1")}],
        run_id=name,
        source_root="C:/ev14a",
    )
    IndexingController(db, cfg).index_run(run_id)
    uid = next(iter(mapping.values()))
    extent = 1000.0 / MM_PER_PT  # exactly 1000 mm at 1:1
    association = json.dumps(
        {"status": "associated", "footprint": [0.0, 100.0, extent, 200.0]}
    )
    rows = [
        # (annotation, printed text, value, scale agreement, alternatives)
        ("kA", "1000", 1000.0, 1, alternatives_a),
        ("kB", "900", 900.0, 0, alternatives_b),
    ]
    with db.conn:
        for key, text, value, agree, alternatives in rows:
            db.conn.execute(
                "INSERT INTO dimension_annotations "
                "(annotation_key, run_id, page_uid, stage, status, printed_text, printed_value, "
                "orientation, text_bbox_json, dimension_line, boundary0, boundary1, span_pt, "
                "declared_scale_denominator, scale_agreement, termination_json, alternatives_json, "
                "association_json, reason, evidence_json, extractor_version, created_at, "
                "annotation_kind, printed_unit, unit_status, view_key) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    key, run_id, uid, "stage3", "supported", text, value, "H",
                    "[0,0,10,10]", 150.0, 0.0, extent, extent, 1, agree, "{}",
                    alternatives, association, "x", "{}", "x",
                    "2026-01-01T00:00:00Z", "linear_dimension", "mm",
                    "explicit_drawing_declaration", "view1",
                ),
            )
    return db, run_id


def test_f2_ri1_overall_alternative_is_recorded_as_nested(make_config):
    """Owner shape (i), the EV-9A-F modelled case.

    The overall reading owns the 900 mm alternative extent, so the two readings
    are a nested overall/member relation, not one duplicate extent: no conflict
    finding. Documented behaviour, not a defect.

    member-only alternatives remain a conflict by design (safe direction); see
    EV-14A F2 and the queue log.
    """

    cfg = make_config()
    db, run_id = _duplicate_dimension_db(
        cfg,
        "run-ev14a-f2-overall-alternative",
        json.dumps(
            [{"orientation": "H", "boundaries": [0.0, 900.0 / MM_PER_PT]}]
        ),
    )
    try:
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 0
        assert result.groups[0].outcome == OUTCOME_NESTED
    finally:
        db.close()


def test_f2_ri1_member_only_alternative_stays_a_conflict(make_config):
    """Owner shape (ii): only the member reading owns the 900 mm alternative.

    The relation cannot be established from the member's own alternative, so
    the identical drawn extent with two printed values stays an inquiry-level
    conflict (the safe direction). Documented behaviour, not a defect.

    member-only alternatives remain a conflict by design (safe direction); see
    EV-14A F2 and the queue log.
    """

    cfg = make_config()
    db, run_id = _duplicate_dimension_db(
        cfg,
        "run-ev14a-f2-member-alternative",
        "[]",
        json.dumps(
            [{"orientation": "H", "boundaries": [0.0, 900.0 / MM_PER_PT]}]
        ),
    )
    try:
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 1
        assert result.groups[0].outcome == OUTCOME_CONFLICTING
    finally:
        db.close()


def test_ri1_same_extent_without_alternatives_is_a_conflict(make_config):
    """Held claim: without a plausible shorter extent the group stays a conflict."""

    cfg = make_config()
    db, run_id = _duplicate_dimension_db(cfg, "run-ev14a-ri1-held", "[]")
    try:
        result = detect_duplicate_dimensions(db, run_id)
        assert result.conflicting_groups == 1
        assert result.groups[0].outcome == OUTCOME_CONFLICTING
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Held claim: R-E1 still reports a real duplicate inside one project
# ---------------------------------------------------------------------------


def test_re1_duplicate_inside_one_project_still_reported(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id = _page_group(
            cfg,
            db,
            [
                _page("p1a.pdf", "A-101", "P1"),
                _page("p1b.pdf", "A-101", "P1"),
                _page("p2a.pdf", "A-101", "P2"),
            ],
            "run-ev14a-re1-held",
        )
        DetectionController(db, cfg).detect(run_id, rule_ids=["R-E1"])
        findings = _findings(db, run_id, "R-E1")
        assert len(findings) == 1
        comparison = json.loads(findings[0]["comparison_json"] or "{}")
        assert comparison.get("project_scope") == "P1"
        assert len(comparison.get("pages") or []) == 2


# ---------------------------------------------------------------------------
# Held claim: rules are deterministic under shuffled input order
# ---------------------------------------------------------------------------


def _fingerprints(candidates):
    return sorted(candidate.fingerprint() for candidate in candidates)


def _evaluation_keys(result):
    return sorted(
        (
            evaluation.scope_kind,
            evaluation.scope_key,
            evaluation.outcome,
            int(evaluation.records_examined),
            int(evaluation.records_applicable),
        )
        for evaluation in result.evaluations
    )


def test_rules_are_deterministic_under_shuffled_rows(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [
            _page("p1.pdf", "A-101", "P1"),
            _page("p2.pdf", "A-101", "P1"),
            _page("p3.pdf", "A-101", "P2"),
            _page("p4.pdf", "A-102-X", "P1"),
            _page("p5.pdf", "A-103", "P1"),
            _page("p6.pdf", "A-104", "P1", extra=[]),
            _page("p7.pdf", "A-105", "P1"),
            _page("p8.pdf", "A-106", "P2"),
        ]
        run_id, mapping = _prepare(cfg, db, pages, "run-ev14a-det")
        _insert_conflicting_dimensions(db, run_id, mapping["p5.pdf"])
        controller = DetectionController(db, cfg)
        context = controller._build_context(run_id, "det-ev14a")
        shuffled = list(context.identities)
        random.Random(7).shuffle(shuffled)
        other = dataclasses.replace(
            context,
            identities=shuffled,
            refs=list(reversed(context.refs)),
            markers=list(reversed(context.markers)),
            run_pages=list(reversed(context.run_pages)),
        )
        findings_per_rule: dict[str, int] = {}
        for rule in ALL_RULES:
            first = rule.evaluate(context)
            second = rule.evaluate(other)
            findings_per_rule[rule.rule_id] = len(first.candidates)
            assert _fingerprints(first.candidates) == _fingerprints(second.candidates), (
                rule.rule_id
            )
            assert _evaluation_keys(first) == _evaluation_keys(second), rule.rule_id
        # EV-14F: non-vacuity. A determinism probe over zero findings proves
        # nothing, so the fixture must produce findings and at least three rules
        # must actually fire. The observed counts are asserted, not lowered.
        assert ALL_RULES, "the rule set is empty"
        fired = {rid: count for rid, count in findings_per_rule.items() if count > 0}
        assert len(fired) >= 3, fired
        assert {"R-E1", "R-H1", "R-I1"} <= set(fired), fired


def _insert_conflicting_dimensions(db, run_id: str, page_uid: str) -> None:
    """Two readings on one drawn extent with different printed values (R-I1)."""

    extent = 1000.0 / MM_PER_PT
    association = json.dumps(
        {"status": "associated", "footprint": [0.0, 100.0, extent, 200.0]}
    )
    with db.conn:
        for key, text, value, agree in (
            ("kA", "1000", 1000.0, 1),
            ("kB", "900", 900.0, 0),
        ):
            db.conn.execute(
                "INSERT INTO dimension_annotations "
                "(annotation_key, run_id, page_uid, stage, status, printed_text, printed_value, "
                "orientation, text_bbox_json, dimension_line, boundary0, boundary1, span_pt, "
                "declared_scale_denominator, scale_agreement, termination_json, alternatives_json, "
                "association_json, reason, evidence_json, extractor_version, created_at, "
                "annotation_kind, printed_unit, unit_status, view_key) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    key, run_id, page_uid, "stage3", "supported", text, value, "H",
                    "[0,0,10,10]", 150.0, 0.0, extent, extent, 1, agree, "{}",
                    "[]", association, "x", "{}", "x",
                    "2026-01-01T00:00:00Z", "linear_dimension", "mm",
                    "explicit_drawing_declaration", "view1",
                ),
            )


# ---------------------------------------------------------------------------
# Held claim: every rule degrades on a pre-change row shape, never raises
# ---------------------------------------------------------------------------


def test_all_rules_degrade_on_legacy_rows(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [
            _page("a.pdf", "A-101", "P1"),
            _page("b.pdf", "A-101", "P1"),
            _page("c.pdf", "A-102-X", "P1"),
            _page("d.pdf", "A-103", "P2"),
        ]
        run_id = _page_group(cfg, db, pages, "run-ev14a-legacy")
        with db.conn:
            for row in db.conn.execute(
                "SELECT identity_id, evidence_json FROM drawing_identities "
                "WHERE run_id=?",
                (run_id,),
            ).fetchall():
                evidence = json.loads(row["evidence_json"] or "{}")
                evidence.pop("identity_guard", None)
                evidence.pop("set_identity_scope", None)
                db.conn.execute(
                    "UPDATE drawing_identities SET evidence_json=? WHERE identity_id=?",
                    (json.dumps(evidence), row["identity_id"]),
                )
            db.conn.execute(
                "DELETE FROM titleblock_fields WHERE run_id=? "
                "AND field_key IN ('project_number','project')",
                (run_id,),
            )
        context = DetectionController(db, cfg)._build_context(run_id, "det-legacy")
        assert context.project_by_page == {}
        assert context.project_name_by_page == {}
        for rule in ALL_RULES:
            rule.evaluate(context)


# ---------------------------------------------------------------------------
# Held claim: R-J7 tolerates malformed termination_json (fuzz, fixed seed)
# ---------------------------------------------------------------------------


def test_rj7_fuzz_malformed_rows_do_not_raise(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [_page("p.pdf", "A-101", "P1")]
        run_id, mapping = _prepare(cfg, db, pages, "run-ev14a-fuzz")
        uid = next(iter(mapping.values()))
        rng = random.Random(14)
        weird = [None, "", "x", 0, -1, 1e308, float("nan"), float("inf"),
                 -0.0, 1, 2, [0, 1], [1, 0], [0, 0], {"a": 1}, [], {}, "nan"]
        reachable_shells = 0
        result = None
        for index in range(220):
            # EV-14F: the EV-14A version of this probe was VACUOUS. It never
            # set ``unit_status`` and gated origin/raster randomly, so 0 of the
            # 220 rows reached the shadow classifier (measured on the pre-change
            # tree). Every third row now carries a complete valid reading shell
            # so the malformed termination/evidence shapes are actually
            # classified; the other rows keep the full malformed spread.
            reachable = index % 3 == 0
            if reachable:
                termination = {
                    "coordinate_orientation": "H",
                    "boundaries": [0.0, 100.0],
                    "ends": [
                        {"kind": "extension_line",
                         "segment": {"x0": 0.0, "y0": 0.0, "x1": 0.0, "y1": 100.0}},
                        {"kind": "extension_line",
                         "segment": {"x0": 100.0, "y0": 0.0, "x1": 100.0, "y1": 100.0}},
                    ],
                }
                evidence = {
                    "evidence_origin": "native",
                    "raster_apparatus": None,
                    "candidate_selection": {
                        "plausible_geometry_count": 1,
                        "geometry_stable": True,
                    },
                    "measurement_corroboration": {
                        "status": rng.choice(["contradicted", "corroborated"])
                    },
                }
                params = (
                    f"k{index}", run_id, uid, "stage3", "supported", "100", 100.0,
                    "H", "[0,0,10,10]", 10.0, 0.0, 100.0, 100.0, 50, 1,
                    json.dumps(termination), "[]", "x", json.dumps(evidence), "x",
                    "2026-01-01T00:00:00Z", "linear_dimension", "mm",
                    "explicit_drawing_declaration", "explicit", "declared",
                    "view1",
                )
                reachable_shells += 1
            else:
                termination = {
                    "coordinate_orientation": rng.choice(["H", "V", "", None]),
                    "boundaries": rng.choice(
                        [[0.0, 100.0], [100.0, 0.0], [0.0], [], None, "x",
                         [0.0, float("nan")], [-5.0, 5.0]]
                    ),
                    "ends": rng.choice(
                        [
                            [
                                {"kind": "extension_line",
                                 "segment": {"x0": 0.0, "y0": 0.0, "x1": 0.0, "y1": 100.0}},
                                {"kind": "extension_line",
                                 "segment": {"x0": 100.0, "y0": 0.0,
                                             "x1": 100.0, "y1": 100.0}},
                            ],
                            [{"kind": "extension_line",
                              "segment": {"x0": rng.choice(weird), "y0": 0.0,
                                          "x1": 0.0, "y1": 100.0}}],
                            [{"kind": "other"}],
                            [],
                            None,
                            "junk",
                        ]
                    ),
                }
                evidence = {
                    "evidence_origin": rng.choice(["native", "ocr", None]),
                    "raster_apparatus": rng.choice([None, {}, True, {"x": 1}]),
                    "candidate_selection": rng.choice(
                        [
                            {"plausible_geometry_count": 1, "geometry_stable": True},
                            {"plausible_geometry_count": rng.choice(
                                [0, -1, 2, "1", None]),
                             "geometry_stable": rng.choice(
                                 [True, False, "yes", None])},
                            "junk", None, {},
                        ]
                    ),
                    "measurement_corroboration": rng.choice(
                        [{"status": "contradicted"}, {"status": "corroborated"},
                         "junk", None]
                    ),
                }
                params = (
                    f"k{index}", run_id, uid, "stage3",
                    rng.choice(["supported", "ambiguous", "refused"]),
                    rng.choice(["100", "", "1 000", "nan"]),
                    rng.choice([100.0, -100.0, 0.0, 1e308, 25.0]),
                    rng.choice(["H", "V", ""]),
                    rng.choice(["[]", "[1,2,3,4]", "junk"]),
                    rng.choice([10.0, 0.0, float("nan"), None]),
                    rng.choice([0.0, 100.0, float("nan"), None]),
                    rng.choice([100.0, 0.0, float("nan"), None]),
                    rng.choice([100.0, -100.0, 0.0, float("nan")]),
                    rng.choice([50, 0, -50, None]),
                    rng.choice([0, 1]),
                    json.dumps(termination),
                    "[]",
                    "x",
                    json.dumps(evidence),
                    "x",
                    "2026-01-01T00:00:00Z",
                    "linear_dimension",
                    rng.choice(["mm", "", None]),
                    rng.choice(["explicit_drawing_declaration", None]),
                    rng.choice(["explicit", None]),
                    rng.choice(["declared", None]),
                    rng.choice(["view1", ""]),
                )
            with db.conn:
                db.conn.execute(
                    "INSERT OR REPLACE INTO dimension_annotations "
                    "(annotation_key, run_id, page_uid, stage, status, printed_text, "
                    "printed_value, orientation, text_bbox_json, dimension_line, boundary0, "
                    "boundary1, span_pt, declared_scale_denominator, scale_agreement, "
                    "termination_json, alternatives_json, reason, evidence_json, "
                    "extractor_version, created_at, annotation_kind, printed_unit, "
                    "unit_status, view_scale_status, view_assignment, view_key) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    params,
                )
            # Any exception is the defect the fuzz looks for.
            result = shadow_chain_member_contradictions(db.conn, run_id)
        assert result is not None
        reached = int(result.counts.get("readings_included") or 0)
        assert reached >= 55, (
            f"only {reached} of 220 fuzz rows reached the shadow classifier "
            f"({reachable_shells} valid shells); a vacuous fuzz proves nothing"
        )


# ---------------------------------------------------------------------------
# Held claim: the title-block shadow is inert and costs one call per set
# ---------------------------------------------------------------------------


def test_shadow_guard_runs_once_per_complete_set(make_config, monkeypatch):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages = [
            _page(f"p{i:02d}.pdf", f"A-{100 + i}", "P1") for i in range(50)
        ]
        run_id, _mapping = seed_run(db, pages, run_id="run-ev14a-inert", source_root="C:/ev14a")
        calls = {"count": 0}
        original = identity_guard.read_document

        def counting(*args, **kwargs):
            calls["count"] += 1
            return original(*args, **kwargs)

        monkeypatch.setattr(identity_guard, "read_document", counting)
        IndexingController(db, cfg).index_run(run_id)
        assert calls["count"] == 1  # one whole-set read, not one per page
        DetectionController(db, cfg).detect(run_id)
        build_coverage_summary(db, run_id)
        assert calls["count"] == 1  # detection and coverage only read evidence


def test_shadow_module_is_not_imported_by_the_package_or_rules():
    engine_root = str(Path(__file__).resolve().parents[1])
    code = (
        "import sys, bim_engine;"
        "print('pkg', 'bim_engine.titleblock_shadow' in sys.modules);"
        "import bim_engine.rules;"
        "print('rules', 'bim_engine.titleblock_shadow' in sys.modules);"
        "import bim_engine.detection;"
        "print('detection', 'bim_engine.titleblock_shadow' in sys.modules);"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONPATH": engine_root},
    )
    assert result.returncode == 0, result.stderr[-800:]
    lines = result.stdout.splitlines()
    assert "pkg False" in lines
    assert "rules False" in lines
    # The guard itself is imported by the detection/indexing modules; that is
    # the only intentional use of the shadow reader.
    assert "detection True" in lines


# ---------------------------------------------------------------------------
# Held claim: the guard is withdrawn on a partial set and restored on a
# complete one, and a legitimate per-file constant is not silenced.
# ---------------------------------------------------------------------------


def _constant_file(cfg, db, run_id, pages_in_file=4, confirmed=True):
    pages = [
        {
            "rel_path": "set.pdf",
            "sha": "f" * 64,
            "page_index": index,
            "spans": title_block_spans(
                f"Q-91{index:02d}" if not confirmed else "A-101", project="77031"
            ),
        }
        for index in range(pages_in_file)
    ]
    run_id, mapping = seed_run(db, pages, run_id=run_id, source_root="C:/ev14a")
    IndexingController(db, cfg).index_run(run_id)
    file_uids = [uid for key, uid in mapping.items() if key.startswith("set.pdf")]
    if not confirmed:
        with db.conn:
            for uid in file_uids:
                db.conn.execute(
                    "UPDATE drawing_identities SET full_identifier='9900417', "
                    "normalized_identifier='9900417', titleblock_identifier='9900417' "
                    "WHERE run_id=? AND page_uid=?",
                    (run_id, uid),
                )
        IndexStore(db).annotate_identity_guard(run_id)
    return run_id, file_uids


def test_guard_withdrawn_on_partial_and_restored_on_complete(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, file_uids = _constant_file(cfg, db, "run-ev14a-partial", confirmed=False)
        store = IndexStore(db)
        rows = {row["page_uid"]: row for row in store.iter_identities(run_id)}
        assert all(identity_guard.guard_reason(rows[uid]) for uid in file_uids)
        store.mark_pending(run_id, file_uids[0], "ev14a partial pass")
        IndexingController(db, cfg).index_run(run_id, limit=0)
        rows = {row["page_uid"]: row for row in store.iter_identities(run_id)}
        assert all(identity_guard.guard_reason(rows[uid]) is None for uid in file_uids)
        # A complete set recomputes the decision from the unchanged columns.
        store.mark_indexed(run_id, file_uids[0], INDEX_RULE_VERSION, {})
        assert store.annotate_identity_guard(run_id) == 4
        rows = {row["page_uid"]: row for row in store.iter_identities(run_id)}
        assert all(identity_guard.guard_reason(rows[uid]) for uid in file_uids)


def test_legitimate_confirmed_per_file_number_is_not_silenced(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        run_id, file_uids = _constant_file(cfg, db, "run-ev14a-legit", confirmed=True)
        rows = {row["page_uid"]: row for row in IndexStore(db).iter_identities(run_id)}
        assert all(rows[uid]["full_identifier"] == "A-101" for uid in file_uids)
        assert all(identity_guard.guard_reason(rows[uid]) is None for uid in file_uids)


# ---------------------------------------------------------------------------
# Held claim: an old index version re-queues only the run that is indexed
# ---------------------------------------------------------------------------


def test_requeue_of_an_old_index_version_is_scoped_to_its_own_run(make_config):
    cfg = make_config()
    with Database(cfg.db_path) as db:
        db.init_schema()
        pages_a = [_page(f"a{i}.pdf", f"A-{100 + i}", "P1") for i in range(4)]
        pages_b = [_page(f"b{i}.pdf", f"B-{100 + i}", "P2") for i in range(3)]
        run_a, _ = seed_run(db, pages_a, run_id="run-ev14a-a", source_root="C:/ev14a")
        run_b, _ = seed_run(db, pages_b, run_id="run-ev14a-b", source_root="C:/ev14a")
        controller = IndexingController(db, cfg)
        controller.index_run(run_a)
        controller.index_run(run_b)
        store = IndexStore(db)
        assert INDEX_RULE_VERSION == "2.9.22"
        with db.conn:
            db.conn.execute(
                "UPDATE index_states SET rule_version='2.9.21' WHERE run_id=?", (run_a,)
            )
            db.conn.execute(
                "UPDATE index_run_meta SET rule_version='2.9.21' WHERE run_id=?", (run_a,)
            )
        assert len(store.pending_pages(run_a, INDEX_RULE_VERSION)) == 4
        assert store.pending_pages(run_b, INDEX_RULE_VERSION) == []
        before = {
            row["page_uid"]: row["rule_version"]
            for row in db.conn.execute(
                "SELECT page_uid, rule_version FROM index_states WHERE run_id=?", (run_b,)
            )
        }
        outcome = controller.index_run(run_a)
        after = {
            row["page_uid"]: row["rule_version"]
            for row in db.conn.execute(
                "SELECT page_uid, rule_version FROM index_states WHERE run_id=?", (run_b,)
            )
        }
        assert getattr(outcome, "indexed", None) == 4
        assert before == after


# ---------------------------------------------------------------------------
# Held claim: pre-migration backup lifecycle (schema stays v18)
# ---------------------------------------------------------------------------


def _backups(path: Path):
    return sorted(path.parent.glob(path.name + ".pre-v*.bak"))


def test_migration_backup_lifecycle(tmp_path):
    assert SCHEMA_VERSION == 18
    path = tmp_path / "db.sqlite"
    db = Database(path)
    db.init_schema()
    with db.conn:
        db.conn.execute("UPDATE meta SET value='17' WHERE key='schema_version'")

    migrated = Database(path)
    migrated.init_schema()
    assert migrated.migration_backup_path is not None
    assert migrated.migrated_from_version == 17
    assert len(_backups(path)) == 1

    # Opening an already-migrated database writes no second backup.
    again = Database(path)
    again.init_schema()
    assert again.migration_backup_path is None
    assert len(_backups(path)) == 1

    # Rotation keeps the three newest backups of this exact file.
    for _ in range(5):
        migrated._create_verified_migration_backup(17)
    assert len(_backups(path)) == 3

    # A database at the current schema is not backed up.
    current = tmp_path / "current.sqlite"
    fresh = Database(current)
    fresh.init_schema()
    fresh.init_schema()
    assert _backups(current) == []


def test_newer_schema_is_refused_and_not_backed_up(tmp_path):
    path = tmp_path / "newer.sqlite"
    db = Database(path)
    db.init_schema()
    with db.conn:
        db.conn.execute("UPDATE meta SET value='99' WHERE key='schema_version'")
    db.close()
    with pytest.raises(RuntimeError, match="newer than this engine"):
        Database(path).init_schema()
    assert _backups(path) == []


def test_loser_of_the_migration_lock_applies_nothing(tmp_path):
    path = tmp_path / "lock.sqlite"
    db = Database(path)
    db.init_schema()
    with db.conn:
        db.conn.execute("UPDATE meta SET value='17' WHERE key='schema_version'")
    winner = Database(path)
    winner.init_schema()
    loser = Database(path)
    assert loser._prepare_migration_backup(17) == (None, None)
    loser.close()
    conn = sqlite3.connect(path)
    try:
        version = conn.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert version == "18"


# ---------------------------------------------------------------------------
# Held claim: normal printed references survive the new suppression rules
# ---------------------------------------------------------------------------


def _body(text):
    return [span(text, 60, 300, 900, 312, 9.0, block_no=3, line_no=0)]


def test_reference_extraction_normal_forms_still_work():
    target = "77031-TC-902-20100-3-00-001"
    cases = {
        "punctuation": f"sjÃ¡ teikningu ({target}).",
        "list": (
            "sjÃ¡ teikningar 77031-TC-902-20100-3-00-001, "
            "77031-TC-902-20100-3-00-002 og 77031-TC-902-20100-3-00-003"
        ),
        "range": "sjÃ¡ teikningar 77031-TC-902-20100-3-00-001 - 77031-TC-902-20100-3-00-003",
    }
    for label, text in cases.items():
        _ident, (refs, _markers) = _extract(_tb() + _body(text))
        admitted = [r for r in refs if r.normalized_identifier.startswith("77031-TC-902-20100")]
        assert admitted, label

    for text in ("refer to A500 SERIES sheets", "SERIES A500 sheets apply"):
        _ident, (refs, _markers) = _extract(_tb() + _body(text))
        assert not any(r.normalized_identifier == "A500" for r in refs), text

    _ident, (refs, _markers) = _extract(_tb() + _body("printed 11.06.2025 17:18"))
    assert not any("2025" in r.normalized_identifier for r in refs)

