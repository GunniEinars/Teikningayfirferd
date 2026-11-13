"""PHASE 3A — read-only previous-decision planner (derive-on-read).

These tests exercise the *production* extract -> index -> detect path and the
real human-review writer. Findings are never hand-inserted for the ordinary
rule cases; the only direct rows are explicit test-only metadata, the R-H1
context-unproven case and the 3000-finding performance fixture allowed by the
slice.

The carried decision is a projection only. No test may observe a review column,
review event, finding or comparison change because the contract was built.
"""

from __future__ import annotations

import hashlib
import json
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

import fitz
import pytest

from bim_engine.config import Config
from bim_engine.constants import (
    INDEX_RULE_VERSION,
    REVIEW_ORIGIN_HUMAN_LOCAL,
    SCHEMA_VERSION,
)
from bim_engine.controller import ProcessingController
from bim_engine.detection import DetectionController
from bim_engine.indexing import IndexingController
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_PHASE,
)
from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract
from bim_engine.review_mutation import apply_review
from bim_engine.storage import Database, utcnow
from bim_engine.visual_store import VisualStore
from tests._pdf_fixture import drawing_pdf
from tests._pdf_save import save_deterministic
from tests._seed import seed_run

from bim_engine.review_carry import (
    REVIEW_CARRY_VERSION,
    plan_previous_decisions,
)


NUMBER = "99001-XX-902-20200-1-00-"
MISSING = "99001-XX-902-20200-3-10-999"
FRESH_NOTE = "Fresh review after verified source change; previous_run={}"
RULES = ("R-A1", "R-D1", "R-E1")
ISOLATED = ("R-A1",)


@dataclass
class Workspace:
    db: Database
    cfg: Config
    src: Path
    data: Path


@pytest.fixture
def ws(tmp_path):
    src = tmp_path / "src"
    data = tmp_path / "data"
    src.mkdir(parents=True, exist_ok=True)
    cfg = Config(data_dir=data, source_root=src, min_native_text_chars=20)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    try:
        yield Workspace(db=db, cfg=cfg, src=src, data=data)
    finally:
        db.close()


def _sheet(path: Path, *, number: str, extra: str | None = None,
           callouts: tuple[dict, ...] = ()) -> None:
    drawing_pdf(
        path,
        number=number,
        callouts=callouts,
        deterministic=True,
    )
    if extra:
        doc = fitz.open(str(path))
        page = doc[0]
        page.insert_text((60.0, 300.0), extra, fontsize=9.0)
        temporary = path.with_suffix(".changed.pdf")
        save_deterministic(doc, temporary)
        doc.close()
        temporary.replace(path)


def _write_corpus(
    src: Path,
    *,
    extra_sheet: bool = False,
    change_a41: bool = False,
) -> None:
    """Three sheets that produce R-A1, R-D1 and R-E1 through the real rules."""
    src.mkdir(parents=True, exist_ok=True)
    _sheet(
        src / (NUMBER + "A41.pdf"),
        number=NUMBER + "A41",
        callouts=(
            {"target": MISSING, "marker_label": "1", "glyph": "SECT"},
        ),
        extra="BREYTT EFNI" if change_a41 else None,
    )
    # File name A42 but printed title-block number A41: R-A1 on this page and
    # a duplicate A41 identity (R-E1) with the first page.
    _sheet(src / (NUMBER + "A42.pdf"), number=NUMBER + "A41")
    _sheet(src / (NUMBER + "A43.pdf"), number=NUMBER + "A43")
    if extra_sheet:
        _sheet(src / (NUMBER + "A44.pdf"), number=NUMBER + "A44")


def _write_isolated(src: Path, *, number: str) -> None:
    """One sheet with a file-name/title-block disagreement for chain tests."""
    src.mkdir(parents=True, exist_ok=True)
    _sheet(src / (NUMBER + "A42.pdf"), number=number)


def _run(ws: Workspace, *, rules: tuple[str, ...] = RULES) -> str:
    run_id = ProcessingController(ws.db, ws.cfg).start_run(ws.src).run_id
    IndexingController(ws.db, ws.cfg).index_run(run_id)
    DetectionController(ws.db, ws.cfg).detect(run_id, rule_ids=list(rules))
    return run_id


def _link(ws: Workspace, current: str, previous: str) -> None:
    ws.db.update_run(current, notes=FRESH_NOTE.format(previous))


def _finding(ws: Workspace, run_id: str, rule_id: str):
    return ws.db.conn.execute(
        "SELECT * FROM findings WHERE run_id = ? AND rule_id = ? "
        "ORDER BY finding_id LIMIT 1",
        (run_id, rule_id),
    ).fetchone()


def _review(ws: Workspace, run_id: str, row, status: str, *, note: str | None = None):
    return apply_review(
        ws.db,
        run_id=run_id,
        finding_kind="phase3_finding",
        finding_id=int(row["finding_id"]),
        new_status=status,
        note=note,
        reviewed_by="prófari",
        expected_revision=int(row["review_revision"] or 0),
    )


def _previous_decision(contract: dict, *, rule_id: str | None = None,
                       kind: str | None = None, fingerprint: str | None = None):
    for finding in contract["findings"]:
        if rule_id is not None and finding.get("rule_id") != rule_id:
            continue
        if kind is not None and finding.get("kind") != kind:
            continue
        if fingerprint is not None and finding.get("fingerprint") != fingerprint:
            continue
        return finding.get("previous_decision")
    raise AssertionError(
        f"finding not found in contract: rule_id={rule_id!r} "
        f"kind={kind!r} fingerprint={fingerprint!r}"
    )


def _contract_finding(contract: dict, *, rule_id: str):
    for finding in contract["findings"]:
        if finding.get("rule_id") == rule_id:
            return finding
    raise AssertionError(f"finding not in contract: {rule_id}")


def _dump_review_state(db: Database, run_ids: list[str]) -> str:
    """Canonical SHA-256 of every review-relevant row for the given runs."""
    digest = hashlib.sha256()
    for run_id in run_ids:
        for sql in (
            "SELECT * FROM findings WHERE run_id = ? ORDER BY finding_id",
            "SELECT * FROM visual_findings WHERE run_id = ? "
            "ORDER BY visual_finding_id",
            "SELECT * FROM review_events WHERE run_id = ? ORDER BY event_id",
        ):
            for row in db.conn.execute(sql, (run_id,)):
                digest.update(json.dumps(dict(row), sort_keys=True).encode("utf-8"))
                digest.update(b"\n")
    return digest.hexdigest()


def _insert_run_metadata(db: Database, run_id: str, *, detection_id: str | None = None):
    now = utcnow()
    db.conn.execute(
        "INSERT OR REPLACE INTO index_run_meta "
        "(run_id, rule_version, profile, started_at, completed_at, status) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (run_id, INDEX_RULE_VERSION, "auto", now, now, "completed"),
    )
    db.conn.execute(
        "INSERT INTO detection_runs "
        "(detection_id, run_id, rule_set_version, status, started_at, "
        "completed_at, engine_version, schema_version) "
        "VALUES (?, ?, '3.14.0', 'completed', ?, ?, 'test', ?)",
        (detection_id or f"det-{run_id}", run_id, now, now, SCHEMA_VERSION),
    )
    db.conn.commit()


def _visual_run(db: Database, run_id: str) -> str:
    visual_run_id = f"vrun-{run_id}"
    visual = VisualStore(db)
    visual.create_visual_run(
        visual_run_id,
        run_id,
        NATIVE_DIMENSION_COMPARISON_PHASE,
        provider="deterministic",
        model="deterministic",
        model_version="1.0.0",
        prompt_version="1.0.0",
        response_schema_version="1.0.0",
        visual_rule_version="1.0.0",
        engine_version="test",
        schema_version=SCHEMA_VERSION,
        visual_config={},
        manifest_fingerprint=None,
        index_digest=None,
        detection_id=f"det-{run_id}",
        authorized=False,
        is_live=False,
        budget={},
        status="completed",
    )
    visual.set_visual_run_status(visual_run_id, "completed", completed=True)
    return visual_run_id


def _visual_comparison(source_page_uid: str, target_page_uid: str) -> dict:
    return {
        "pipeline": "v1_native",
        "scope": "type_level",
        "correspondence_basis": "printed_element_mark+dimension_line_association",
        "relationship": None,
        "print_value_used_for_identity": False,
        "native_dimension_comparison_version": "1.22.0",
        "comparison_engine_version": "1.22.0",
        "source": {"page_uid": source_page_uid, "pdf_x": 10.0, "pdf_y": 20.0},
        "target": {"page_uid": target_page_uid, "pdf_x": 30.0, "pdf_y": 40.0},
    }


def _insert_visual_finding(db: Database, run_id: str, *, fingerprint: str,
                           source_page_uid: str, target_page_uid: str):
    visual = VisualStore(db)
    vrid = _visual_run(db, run_id)
    vfid, _ = visual.upsert_visual_finding(
        vrid,
        run_id,
        fingerprint=fingerprint,
        category="dimension_conflict",
        confidence="verified",
        severity="warning",
        title_is="Prófun",
        summary_is="Prófun",
        detail_is="Prófun",
        reviewer_action_is=None,
        uncertainty_is=None,
        source_identifier="X",
        source_page_uid=source_page_uid,
        target_identifiers=["Y"],
        target_page_uids=[target_page_uid],
        comparison=_visual_comparison(source_page_uid, target_page_uid),
        observation_id=None,
        provider="deterministic",
        model="deterministic",
        prompt_version="1.0.0",
        response_schema_version="1.0.0",
        duplicate_of_finding_id=None,
        duplicate_group_key=None,
    )
    return vfid


# ---------------------------------------------------------------------------
# Candidates and basic classification
# ---------------------------------------------------------------------------


def test_identical_accepted_finding_is_candidate_and_counts_do_not_change(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    ra = _finding(ws, run_a, "R-A1")
    _review(ws, run_a, ra, "accepted", note="Skoðað og samþykkt")

    run_b = _run(ws)
    _link(ws, run_b, run_a)
    contract = build_review_contract(ws.db, run_b)

    decision = _previous_decision(contract, rule_id="R-A1")
    assert decision is not None
    assert decision["classification"] == "candidate"
    assert decision["reason"] is None
    assert decision["status"] == "accepted"
    assert decision["source_run_id"] == run_a
    assert decision["source_finding_id"] == int(ra["finding_id"])
    assert decision["source_kind"] == "phase3_finding"
    assert decision["chain_depth"] == 1
    assert decision["carry_policy_version"] == REVIEW_CARRY_VERSION
    assert decision["note"] == "Skoðað og samþykkt"
    assert contract["review_carry"] == {
        "policy_version": REVIEW_CARRY_VERSION,
        "available": True,
        "reason": None,
        "candidate_count": 1,
        "needs_confirmation_count": 0,
        "reason_counts": {},
        "previous_run_id": run_a,
    }

    current = _contract_finding(contract, rule_id="R-A1")
    assert current["review_status"] == "unreviewed"
    assert contract["counts"]["by_review_status"].get("unreviewed", 0) == int(
        contract["counts"]["total"]
    )
    assert contract["counts"]["by_review_status"].get("accepted", 0) == 0


def test_deferred_is_candidate_and_rejected_resolved_need_confirmation(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    ra = _finding(ws, run_a, "R-A1")
    _review(ws, run_a, ra, "deferred")
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    decision = _previous_decision(build_review_contract(ws.db, run_b), rule_id="R-A1")
    assert decision["classification"] == "candidate"

    # The append-only audit trail keeps every decision. The latest human event
    # is what the carry projection reads, so re-deciding the same finding is
    # enough to exercise rejected/resolved without a second workspace.
    for status in ("rejected", "resolved"):
        row = _finding(ws, run_a, "R-A1")
        _review(ws, run_a, row, status)
        decision = _previous_decision(
            build_review_contract(ws.db, run_b), rule_id="R-A1"
        )
        assert decision["classification"] == "needs_confirmation"
        assert decision["reason"] == "rejected_or_resolved_never_auto"
        assert decision["status"] == status


def test_unreviewed_previous_has_no_entry(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    contract = build_review_contract(ws.db, run_b)
    assert _previous_decision(contract, rule_id="R-A1") is None
    assert contract["review_carry"]["candidate_count"] == 0
    assert contract["review_carry"]["needs_confirmation_count"] == 0


def test_extra_unrelated_sheet_keeps_evidence_local_candidate(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    ra = _finding(ws, run_a, "R-A1")
    _review(ws, run_a, ra, "accepted")

    _write_corpus(ws.src, extra_sheet=True)
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    decision = _previous_decision(build_review_contract(ws.db, run_b), rule_id="R-A1")
    assert decision["classification"] == "candidate"


# ---------------------------------------------------------------------------
# Evidence and context
# ---------------------------------------------------------------------------


def test_changed_sheet_same_fingerprint_different_evidence_is_never_candidate(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    rd1 = _finding(ws, run_a, "R-D1")
    re1 = _finding(ws, run_a, "R-E1")
    _review(ws, run_a, rd1, "accepted")
    _review(ws, run_a, re1, "accepted")

    _write_corpus(ws.src, change_a41=True)
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    contract = build_review_contract(ws.db, run_b)

    for rule_id, previous in (("R-D1", rd1), ("R-E1", re1)):
        current = _finding(ws, run_b, rule_id)
        # The fingerprint deliberately excludes page_uid for these set-level
        # rules; only the evidence page set changes.
        assert current["finding_fingerprint"] == previous["finding_fingerprint"]
        decision = _previous_decision(contract, rule_id=rule_id)
        assert decision["classification"] == "needs_confirmation"
        assert decision["reason"] == "evidence_changed"


def test_context_checker_registry_uses_persisted_q3_fields():
    from bim_engine.review_carry import (
        CONTEXT_CHECKERS,
        REASON_CONTEXT_CHANGED,
        REASON_CONTEXT_UNPROVEN,
    )

    cases = {
        "R-J2": {
            "type_page_uid": "type-page",
            "type_footprint": [0.0, 0.0, 10.0, 10.0],
            "tolerance_mm": 5.0,
        },
        "R-J3": {
            "schedule_page_uid": "schedule-page",
            "defined_marks": ["H1", "G2"],
        },
        "R-J4": {
            "source_page_uid": "source-page",
            "target_page_uid": "target-page",
            "source_rectangle": [0.0, 0.0, 10.0, 20.0],
            "target_rectangle": [0.0, 0.0, 10.0, 20.0],
            "basis": "fabrication",
            "property_kind": "width",
        },
        "R-J6": {
            "source_levels_mm": [0.0, 3.0, 6.0],
            "target_levels_mm": [0.0, 3.0, 6.0],
            "rank": 2,
            "level_count": 3,
        },
        "native_dimension_comparison": {
            "correspondence_basis": "printed_element_mark",
            "pipeline": "v1_native",
            "scope": "type_level",
            "relationship": None,
        },
        "duplicate_submission": {
            "duplicate_submission": {
                "source_hashes": ["a", "b"],
                "page_structure_jaccard": 0.95,
            }
        },
        "project_property": {
            "project_property": {
                "project_scope": "P",
                "property_name": "level",
                "element_identifier": "ST1",
                "direction": "vertical",
                "unit": "mm",
                "datum": "+0",
                "source_value": 1.0,
                "target_value": 1.0,
                "source_page_uid": "a",
                "target_page_uid": "b",
            }
        },
        "grid_subject": {
            "grid_correspondence": {
                "correspondence_basis": "confirmed_cross_page_grid_system",
                "correspondence_version": "1.0.0",
                "comparison_eligible": True,
                "scope": "cross_page_grid_system",
                "system_id": "system",
                "orientation": "horizontal",
                "axis_pair": ["A", "B"],
                "source": {"scale_denominator": 50},
                "target": {"scale_denominator": 50},
            }
        },
    }
    for key, payload in cases.items():
        checker = CONTEXT_CHECKERS[key]
        current = json.loads(json.dumps(payload))
        previous = json.loads(json.dumps(payload))
        assert checker(current, previous) == ("match", None)

        changed = json.loads(json.dumps(payload))
        if key == "R-J2":
            changed["tolerance_mm"] = 6.0
        elif key == "R-J3":
            changed["defined_marks"] = ["H1"]
        elif key == "R-J4":
            changed["basis"] = "hole"
        elif key == "R-J6":
            changed["rank"] = 3
        elif key == "native_dimension_comparison":
            changed["pipeline"] = "v1_project_property"
        elif key == "duplicate_submission":
            changed["duplicate_submission"]["page_structure_jaccard"] = 0.8
        elif key == "project_property":
            changed["project_property"]["source_value"] = 2.0
        elif key == "grid_subject":
            changed["grid_correspondence"]["system_id"] = "other"
        assert checker(changed, json.loads(json.dumps(payload))) == (
            "changed",
            REASON_CONTEXT_CHANGED,
        )

        missing = json.loads(json.dumps(payload))
        if key == "R-J2":
            del missing["type_page_uid"]
        elif key == "R-J3":
            del missing["schedule_page_uid"]
        elif key == "R-J4":
            del missing["source_rectangle"]
        elif key == "R-J6":
            del missing["level_count"]
        elif key == "native_dimension_comparison":
            del missing["scope"]
        elif key == "duplicate_submission":
            missing.pop("duplicate_submission")
        elif key == "project_property":
            missing.pop("project_property")
        elif key == "grid_subject":
            missing.pop("grid_correspondence")
        assert checker(missing, json.loads(json.dumps(payload))) == (
            "unproven",
            REASON_CONTEXT_UNPROVEN,
        )

    for key in ("R-A1", "R-I1", "R-J1", "cross_view", "cross_revision"):
        assert CONTEXT_CHECKERS[key]({}, {}) == ("match", None)
    assert "R-H1" not in CONTEXT_CHECKERS
    assert "R-D1" not in CONTEXT_CHECKERS
    assert "R-E1" not in CONTEXT_CHECKERS
    assert "unknown_future_rule" not in CONTEXT_CHECKERS


def test_rules_without_a_checker_fail_closed_context_unproven(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    for rule_id in ("R-D1", "R-E1"):
        _review(ws, run_a, _finding(ws, run_a, rule_id), "accepted")

    # R-H1 is synthetic here: the rule's stored context is a set-level fact and
    # this slice deliberately has no checker for it.
    page_uid = ws.db.conn.execute(
        "SELECT page_uid FROM run_pages WHERE run_id = ? LIMIT 1", (run_a,)
    ).fetchone()["page_uid"]
    now = utcnow()
    detection = ws.db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? LIMIT 1",
        (run_a,),
    ).fetchone()["detection_id"]
    cursor = ws.db.conn.execute(
        "INSERT INTO findings (run_id, detection_id, first_seen_detection_id, "
        "last_seen_detection_id, finding_fingerprint, rule_id, rule_version, "
        "rule_set_version, category, confidence, severity, title_is, summary_is, "
        "detail_is, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, 'rh1-context-test', 'R-H1', '3.1.0', '3.14.0', "
        "'identity', 'possible', 'inquiry', 'R-H1', 'R-H1', 'R-H1', ?, ?)",
        (run_a, detection, detection, detection, now, now),
    )
    rh1_id = int(cursor.lastrowid)
    ws.db.conn.execute(
        "INSERT INTO finding_drawings (finding_id, relation, ordinal, page_uid) "
        "VALUES (?, 'source', 0, ?)",
        (rh1_id, page_uid),
    )
    ws.db.conn.commit()
    apply_review(
        ws.db,
        run_id=run_a,
        finding_kind="phase3_finding",
        finding_id=rh1_id,
        new_status="accepted",
        reviewed_by="prófari",
    )

    run_b = _run(ws)
    detection_b = ws.db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? LIMIT 1",
        (run_b,),
    ).fetchone()["detection_id"]
    cursor_b = ws.db.conn.execute(
        "INSERT INTO findings (run_id, detection_id, first_seen_detection_id, "
        "last_seen_detection_id, finding_fingerprint, rule_id, rule_version, "
        "rule_set_version, category, confidence, severity, title_is, summary_is, "
        "detail_is, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, 'rh1-context-test', 'R-H1', '3.1.0', '3.14.0', "
        "'identity', 'possible', 'inquiry', 'R-H1', 'R-H1', 'R-H1', ?, ?)",
        (run_b, detection_b, detection_b, detection_b, now, now),
    )
    rh1_b_id = int(cursor_b.lastrowid)
    ws.db.conn.execute(
        "INSERT INTO finding_drawings (finding_id, relation, ordinal, page_uid) "
        "VALUES (?, 'source', 0, ?)",
        (rh1_b_id, page_uid),
    )
    ws.db.conn.commit()
    _link(ws, run_b, run_a)

    contract = build_review_contract(ws.db, run_b)
    for rule_id in ("R-D1", "R-E1", "R-H1"):
        decision = _previous_decision(contract, rule_id=rule_id)
        assert decision["classification"] == "needs_confirmation"
        assert decision["reason"] == "context_unproven"


# ---------------------------------------------------------------------------
# Versions
# ---------------------------------------------------------------------------


def test_version_differences_need_confirmation_and_missing_metadata_unproven(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    ra = _finding(ws, run_a, "R-A1")
    _review(ws, run_a, ra, "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)

    ws.db.conn.execute(
        "UPDATE findings SET rule_version = '0.0.1' WHERE finding_id = ?",
        (int(ra["finding_id"]),),
    )
    ws.db.conn.commit()
    decision = _previous_decision(build_review_contract(ws.db, run_b), rule_id="R-A1")
    assert decision["classification"] == "needs_confirmation"
    assert decision["reason"] == "version_changed"

    ws.db.conn.execute(
        "UPDATE findings SET rule_version = '3.1.0' WHERE finding_id = ?",
        (int(ra["finding_id"]),),
    )
    ws.db.conn.execute(
        "UPDATE index_run_meta SET rule_version = '0.0.1' WHERE run_id = ?",
        (run_a,),
    )
    ws.db.conn.commit()
    decision = _previous_decision(build_review_contract(ws.db, run_b), rule_id="R-A1")
    assert decision["reason"] == "version_changed"

    ws.db.conn.execute(
        "UPDATE index_run_meta SET rule_version = ? WHERE run_id = ?",
        (INDEX_RULE_VERSION, run_a),
    )
    ws.db.conn.execute(
        "UPDATE detection_runs SET engine_version = '0.0.1' WHERE run_id = ?",
        (run_a,),
    )
    ws.db.conn.commit()
    decision = _previous_decision(build_review_contract(ws.db, run_b), rule_id="R-A1")
    assert decision["reason"] == "version_changed"

    ws.db.conn.execute(
        "UPDATE detection_runs SET engine_version = ? WHERE run_id = ?",
        (ws.cfg.engine_version, run_a),
    )
    ws.db.conn.execute(
        "DELETE FROM index_run_meta WHERE run_id = ?", (run_a,)
    )
    ws.db.conn.commit()
    decision = _previous_decision(build_review_contract(ws.db, run_b), rule_id="R-A1")
    assert decision["classification"] == "needs_confirmation"
    assert decision["reason"] == "version_unproven"


# ---------------------------------------------------------------------------
# Human history and current state
# ---------------------------------------------------------------------------


def test_machine_only_history_is_not_a_previous_decision(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    ra = _finding(ws, run_a, "R-A1")
    detection = ws.db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id = ? LIMIT 1",
        (run_a,),
    ).fetchone()["detection_id"]
    now = utcnow()
    # A persisted status without a human event is not provable as a decision.
    ws.db.conn.execute(
        "UPDATE findings SET review_status = 'accepted', reviewed_by = 'machine', "
        "reviewed_at = ?, review_revision = 1 WHERE finding_id = ?",
        (now, int(ra["finding_id"])),
    )
    for origin in ("machine_claim_changed", "carried_from_previous_run"):
        ws.db.conn.execute(
            "INSERT INTO review_events "
            "(run_id, finding_kind, finding_id, finding_fingerprint, "
            "previous_status, new_status, reviewed_by, reviewed_at, "
            "resulting_revision, origin, created_at) "
            "VALUES (?, 'phase3_finding', ?, ?, 'unreviewed', 'accepted', "
            "'machine', ?, 1, ?, ?)",
            (
                run_a,
                int(ra["finding_id"]),
                ra["finding_fingerprint"],
                now,
                origin,
                now,
            ),
        )
    ws.db.conn.commit()

    run_b = _run(ws)
    _link(ws, run_b, run_a)
    contract = build_review_contract(ws.db, run_b)
    assert _previous_decision(contract, rule_id="R-A1") is None


def test_current_already_reviewed_is_not_an_actionable_candidate(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    rb = _finding(ws, run_b, "R-A1")
    _review(ws, run_b, rb, "rejected")

    contract = build_review_contract(ws.db, run_b)
    decision = _previous_decision(contract, rule_id="R-A1")
    assert decision["classification"] == "needs_confirmation"
    assert decision["reason"] == "current_already_reviewed"
    assert contract["review_carry"]["candidate_count"] == 0


def test_machine_stale_current_finding_needs_confirmation(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    rb = _finding(ws, run_b, "R-A1")
    ws.db.conn.execute(
        "UPDATE findings SET last_seen_detection_id = 'older-pass' "
        "WHERE finding_id = ?",
        (int(rb["finding_id"]),),
    )
    ws.db.conn.commit()
    _link(ws, run_b, run_a)

    decision = _previous_decision(build_review_contract(ws.db, run_b), rule_id="R-A1")
    assert decision["classification"] == "needs_confirmation"
    assert decision["reason"] == "current_stale"


# ---------------------------------------------------------------------------
# PHASE 3A-F: current-source verification gates a candidate
# ---------------------------------------------------------------------------


def test_verified_current_source_permits_a_candidate(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)

    contract = build_review_contract(ws.db, run_b)
    assert contract["source_freshness"]["status"] == "current"
    assert contract["source_freshness"]["current"] is True
    assert _previous_decision(contract, rule_id="R-A1")["classification"] == "candidate"

    row = _finding(ws, run_b, "R-A1")
    plan = plan_previous_decisions(
        ws.db,
        run_b,
        source_freshness={"status": "current", "current": True},
    )
    decision = plan.decision_for("phase3_finding", row["finding_fingerprint"])
    assert decision is not None
    assert decision["classification"] == "candidate"
    assert decision["reason"] is None


@pytest.mark.parametrize(
    "state", ("changed", "missing", "unreadable", "unverified", "unavailable")
)
def test_non_current_source_never_yields_a_candidate(ws, state):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)

    target = ws.src / (NUMBER + "A41.pdf")
    if state == "changed":
        target.write_bytes(target.read_bytes() + b"\n% changed after analysis\n")
    elif state == "missing":
        target.unlink()
    elif state == "unreadable":
        # A directory at the registered path exists but is not a readable file.
        target.unlink()
        target.mkdir()
    elif state == "unverified":
        ws.db.conn.execute(
            "UPDATE run_files SET sha256 = NULL WHERE run_id = ? AND rel_path = ?",
            (run_b, target.name),
        )
        ws.db.conn.commit()
    elif state == "unavailable":
        ws.src.rename(ws.src.with_name("src-unavailable"))
    else:  # pragma: no cover - parametrization is closed
        raise AssertionError(state)

    contract = build_review_contract(ws.db, run_b)
    assert contract["source_freshness"]["status"] == state
    assert contract["source_freshness"]["current"] is False
    decision = _previous_decision(contract, rule_id="R-A1")
    assert decision["classification"] == "needs_confirmation"
    assert decision["reason"] == "current_source_unverified"
    assert contract["review_carry"]["candidate_count"] == 0
    assert contract["review_carry"]["reason_counts"] == {
        "current_source_unverified": 1
    }


def test_missing_source_freshness_argument_fails_closed(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)

    row = _finding(ws, run_b, "R-A1")
    for freshness in (None, {}):
        plan = plan_previous_decisions(
            ws.db, run_b, source_freshness=freshness
        )
        decision = plan.decision_for("phase3_finding", row["finding_fingerprint"])
        assert decision is not None
        assert decision["classification"] == "needs_confirmation"
        assert decision["reason"] == "current_source_unverified"
        assert plan.candidate_count == 0

    plan = plan_previous_decisions(ws.db, run_b)
    decision = plan.decision_for("phase3_finding", row["finding_fingerprint"])
    assert decision["classification"] == "needs_confirmation"
    assert decision["reason"] == "current_source_unverified"


def test_source_unverified_keeps_an_existing_needs_confirmation_reason(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "rejected")
    run_b = _run(ws)
    _link(ws, run_b, run_a)

    row = _finding(ws, run_b, "R-A1")
    plan = plan_previous_decisions(ws.db, run_b)
    decision = plan.decision_for("phase3_finding", row["finding_fingerprint"])
    assert decision["classification"] == "needs_confirmation"
    assert decision["reason"] == "rejected_or_resolved_never_auto"


# ---------------------------------------------------------------------------
# Unavailable plans and the display-only chain
# ---------------------------------------------------------------------------


def test_plan_unavailable_reasons_are_truthful_and_contract_builds(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)

    cases = []
    ws.db.update_run(run_b, notes="no pointer here")
    cases.append((build_review_contract(ws.db, run_b), "no_previous_run_pointer"))
    ws.db.update_run(
        run_b,
        notes="Fresh review after verified source change; previous_run=bad&id",
    )
    cases.append((build_review_contract(ws.db, run_b), "malformed_previous_run_note"))
    ws.db.update_run(run_b, notes=FRESH_NOTE.format(run_b))
    cases.append((build_review_contract(ws.db, run_b), "self_referencing_previous_run"))
    ws.db.update_run(run_b, notes=FRESH_NOTE.format("run-missing"))
    cases.append((build_review_contract(ws.db, run_b), "previous_run_not_found"))

    for contract, reason in cases:
        assert contract["review_carry"]["available"] is False
        assert contract["review_carry"]["reason"] == reason
        assert _previous_decision(contract, rule_id="R-A1") is None
        assert contract["contract_version"] == CONTRACT_VERSION

    # A completed detection pass that is present only under a different source
    # root is a cross-project pointer, not a carry source.
    other_src = ws.src.parent / "other-src"
    _write_corpus(other_src)
    other_cfg = Config(
        data_dir=ws.data,
        source_root=other_src,
        min_native_text_chars=20,
    )
    other_cfg.ensure_dirs()
    run_other = ProcessingController(ws.db, other_cfg).start_run(other_src).run_id
    IndexingController(ws.db, other_cfg).index_run(run_other)
    DetectionController(ws.db, other_cfg).detect(run_other, rule_ids=list(ISOLATED))
    ws.db.update_run(run_b, notes=FRESH_NOTE.format(run_other))
    contract = build_review_contract(ws.db, run_b)
    assert contract["review_carry"]["reason"] == "previous_run_cross_project"

    # An incomplete previous detection pass is not a carry source.
    ws.db.conn.execute(
        "UPDATE detection_runs SET status = 'running' WHERE run_id = ?",
        (run_a,),
    )
    ws.db.conn.commit()
    ws.db.update_run(run_b, notes=FRESH_NOTE.format(run_a))
    contract = build_review_contract(ws.db, run_b)
    assert (
        contract["review_carry"]["reason"]
        == "previous_run_detection_incomplete"
    )


def test_chain_shows_nearest_human_decision_and_stops_after_three_links(ws):
    _write_isolated(ws.src, number=NUMBER + "A41")
    run_a = _run(ws, rules=ISOLATED)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws, rules=ISOLATED)
    _link(ws, run_b, run_a)
    run_c = _run(ws, rules=ISOLATED)
    _link(ws, run_c, run_b)

    decision = _previous_decision(
        build_review_contract(ws.db, run_c), rule_id="R-A1"
    )
    assert decision["source_run_id"] == run_a
    assert decision["chain_depth"] == 2

    _review(ws, run_b, _finding(ws, run_b, "R-A1"), "deferred")
    decision = _previous_decision(
        build_review_contract(ws.db, run_c), rule_id="R-A1"
    )
    assert decision["source_run_id"] == run_b
    assert decision["chain_depth"] == 1

    # A decision four links back is outside the display bound.
    run_d = _run(ws, rules=ISOLATED)
    _link(ws, run_d, run_c)
    run_e = _run(ws, rules=ISOLATED)
    _link(ws, run_e, run_d)
    # Make B/C/D undecided so the only decision is A at depth 4.
    for run_id in (run_b, run_c, run_d):
        row = _finding(ws, run_id, "R-A1")
        if row["review_status"] != "unreviewed":
            apply_review(
                ws.db,
                run_id=run_id,
                finding_kind="phase3_finding",
                finding_id=int(row["finding_id"]),
                new_status="unreviewed",
                reviewed_by="prófari",
                expected_revision=int(row["review_revision"] or 0),
            )
    decision = _previous_decision(
        build_review_contract(ws.db, run_e), rule_id="R-A1"
    )
    assert decision is None


# ---------------------------------------------------------------------------
# Visual findings
# ---------------------------------------------------------------------------


def _seed_two_pages(ws: Workspace, run_id: str):
    pages = []
    for name in ("a.pdf", "b.pdf"):
        path = ws.src / name
        path.write_bytes(f"synthetic-{name}".encode("utf-8"))
        pages.append(
            {
                "rel_path": name,
                "sha": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    return seed_run(
        ws.db,
        pages,
        run_id=run_id,
        source_root=str(ws.src),
    )


def test_visual_finding_candidate_and_evidence_changed(ws):
    _, mapping_a = _seed_two_pages(ws, "run-visual-a")
    _insert_run_metadata(ws.db, "run-visual-a")
    source, target = mapping_a["a.pdf"], mapping_a["b.pdf"]
    vfid = _insert_visual_finding(
        ws.db,
        "run-visual-a",
        fingerprint="vfind-carry",
        source_page_uid=source,
        target_page_uid=target,
    )
    apply_review(
        ws.db,
        run_id="run-visual-a",
        finding_kind="visual_finding",
        finding_id=vfid,
        new_status="accepted",
        reviewed_by="prófari",
    )

    _, mapping_b = _seed_two_pages(ws, "run-visual-b")
    _insert_run_metadata(ws.db, "run-visual-b")
    assert mapping_b == mapping_a
    _insert_visual_finding(
        ws.db,
        "run-visual-b",
        fingerprint="vfind-carry",
        source_page_uid=source,
        target_page_uid=target,
    )
    _link(ws, "run-visual-b", "run-visual-a")
    contract = build_review_contract(ws.db, "run-visual-b")
    decision = _previous_decision(
        contract, kind="visual_finding", fingerprint="vfind-carry"
    )
    assert decision["classification"] == "candidate"
    assert decision["source_kind"] == "visual_finding"

    # Same fingerprint, different target page: never a candidate.
    _, mapping_c = _seed_two_pages(ws, "run-visual-c")
    _insert_run_metadata(ws.db, "run-visual-c")
    _insert_visual_finding(
        ws.db,
        "run-visual-c",
        fingerprint="vfind-carry",
        source_page_uid=mapping_c["a.pdf"],
        target_page_uid=mapping_c["a.pdf"],
    )
    _link(ws, "run-visual-c", "run-visual-a")
    decision = _previous_decision(
        build_review_contract(ws.db, "run-visual-c"),
        kind="visual_finding",
        fingerprint="vfind-carry",
    )
    assert decision["classification"] == "needs_confirmation"
    assert decision["reason"] == "evidence_changed"


# ---------------------------------------------------------------------------
# Read-only proof, determinism and performance
# ---------------------------------------------------------------------------


def test_contract_build_does_not_write_any_review_state(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    before = _dump_review_state(ws.db, [run_a, run_b])
    build_review_contract(ws.db, run_b)
    after = _dump_review_state(ws.db, [run_a, run_b])
    assert before == after


def test_two_builds_are_identical(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(ws, run_a, _finding(ws, run_a, "R-A1"), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    first = build_review_contract(ws.db, run_b)
    second = build_review_contract(ws.db, run_b)
    assert first["review_carry"] == second["review_carry"]
    for key in ("findings", "counts"):
        assert first[key] == second[key]


def test_note_is_capped_at_500_characters(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    _review(
        ws,
        run_a,
        _finding(ws, run_a, "R-A1"),
        "accepted",
        note="x" * 600,
    )
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    decision = _previous_decision(build_review_contract(ws.db, run_b), rule_id="R-A1")
    assert len(decision["note"]) == 500
    assert decision["note"].endswith("…")


def _bulk_performance_db(path: Path) -> tuple[Database, str, str]:
    db = Database(path)
    db.init_schema()
    now = utcnow()
    # A real resolvable source root whose bytes match ``run_files.sha256`` keeps
    # the current-source projection verified, so the latency probe measures the
    # manifest cost of the carry projection rather than a fail-closed path.
    source_root = path.parent / "perf-src"
    source_root.mkdir(parents=True, exist_ok=True)
    source_path = source_root / "a.pdf"
    source_path.write_bytes(b"perf-synthetic-source")
    source_sha = hashlib.sha256(source_path.read_bytes()).hexdigest()
    shared_page = "page-perf-shared"
    db.conn.execute(
        "INSERT INTO source_files (sha256, size_bytes, first_seen_at, "
        "validation_status) VALUES ('sha-perf-shared', 1000, ?, 'valid')",
        (now,),
    )
    db.conn.execute(
        "INSERT INTO source_files (sha256, size_bytes, first_seen_at, "
        "validation_status) VALUES (?, ?, ?, 'valid')",
        (source_sha, source_path.stat().st_size, now),
    )
    db.conn.execute(
        "INSERT INTO pages (page_uid, sha256, page_index, extraction_status) "
        "VALUES (?, ?, 0, 'extracted')",
        (shared_page, "sha-perf-shared"),
    )
    for run_id in ("run-perf-a", "run-perf-b"):
        db.conn.execute(
            "INSERT INTO runs (run_id, created_at, started_at, completed_at, "
            "source_root, status, engine_version, schema_version, "
            "min_native_text_chars, notes) "
            "VALUES (?, ?, ?, ?, ?, 'completed', 'test', ?, 20, ?)",
            (run_id, now, now, now, str(source_root), SCHEMA_VERSION, None),
        )
        file_cursor = db.conn.execute(
            "INSERT INTO run_files (run_id, rel_path, sha256, size_bytes, "
            "page_count, status, discovered_at) "
            "VALUES (?, 'a.pdf', ?, 1000, 1, 'extracted', ?)",
            (run_id, source_sha, now),
        )
        rfid = int(file_cursor.lastrowid)
        db.conn.execute(
            "INSERT INTO run_pages (run_id, run_file_id, page_uid, page_index, "
            "status) VALUES (?, ?, ?, 0, 'extracted')",
            (run_id, rfid, shared_page),
        )
        _insert_run_metadata(db, run_id)
    db.conn.execute(
        "UPDATE runs SET notes = ? WHERE run_id = 'run-perf-b'",
        (FRESH_NOTE.format("run-perf-a"),),
    )
    detection_a = db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id='run-perf-a'"
    ).fetchone()["detection_id"]
    detection_b = db.conn.execute(
        "SELECT detection_id FROM detection_runs WHERE run_id='run-perf-b'"
    ).fetchone()["detection_id"]
    for i in range(3000):
        fingerprint = f"perf-{i:05d}"
        finding_a = db.conn.execute(
            "INSERT INTO findings (run_id, detection_id, first_seen_detection_id, "
            "last_seen_detection_id, finding_fingerprint, rule_id, rule_version, "
            "rule_set_version, category, confidence, severity, review_status, "
            "review_note, reviewed_by, reviewed_at, review_revision, title_is, "
            "summary_is, detail_is, created_at, updated_at) "
            "VALUES ('run-perf-a', ?, ?, ?, ?, 'R-A1', '3.1.0', '3.14.0', "
            "'identity', 'verified', 'warning', 'accepted', 'n', 'prófari', ?, 1, "
            "'t', 's', 'd', ?, ?)",
            (
                detection_a,
                detection_a,
                detection_a,
                fingerprint,
                now,
                now,
                now,
            ),
        )
        fid_a = int(finding_a.lastrowid)
        db.conn.execute(
            "INSERT INTO finding_drawings (finding_id, relation, ordinal, page_uid) "
            "VALUES (?, 'source', 0, 'page-perf-shared')",
            (fid_a,),
        )
        db.conn.execute(
            "INSERT INTO review_events (run_id, finding_kind, finding_id, "
            "finding_fingerprint, previous_status, new_status, reviewed_by, "
            "reviewed_at, resulting_revision, origin, created_at) "
            "VALUES ('run-perf-a', 'phase3_finding', ?, ?, 'unreviewed', "
            "'accepted', 'prófari', ?, 1, ?, ?)",
            (fid_a, fingerprint, now, REVIEW_ORIGIN_HUMAN_LOCAL, now),
        )
        finding_b = db.conn.execute(
            "INSERT INTO findings (run_id, detection_id, first_seen_detection_id, "
            "last_seen_detection_id, finding_fingerprint, rule_id, rule_version, "
            "rule_set_version, category, confidence, severity, title_is, "
            "summary_is, detail_is, created_at, updated_at) "
            "VALUES ('run-perf-b', ?, ?, ?, ?, 'R-A1', '3.1.0', '3.14.0', "
            "'identity', 'verified', 'warning', 't', 's', 'd', ?, ?)",
            (
                detection_b,
                detection_b,
                detection_b,
                fingerprint,
                now,
                now,
            ),
        )
        fid_b = int(finding_b.lastrowid)
        db.conn.execute(
            "INSERT INTO finding_drawings (finding_id, relation, ordinal, page_uid) "
            "VALUES (?, 'source', 0, 'page-perf-shared')",
            (fid_b,),
        )
    db.conn.commit()
    return db, "run-perf-a", "run-perf-b"


def _percentile(values: list[float], percent: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = (len(ordered) - 1) * (percent / 100.0)
    low = int(index)
    high = min(low + 1, len(ordered) - 1)
    fraction = index - low
    return ordered[low] * (1.0 - fraction) + ordered[high] * fraction


def test_added_carry_latency_is_below_300ms_for_3000_findings(tmp_path, monkeypatch):
    db, previous, current = _bulk_performance_db(tmp_path / "perf.sqlite3")
    try:
        from bim_engine import review_contract as contract_module

        original = contract_module.plan_previous_decisions

        class _EmptyPlan:
            candidate_count = 0
            needs_confirmation_count = 0
            reason_counts: dict = {}

            def contract(self):
                return {
                    "policy_version": REVIEW_CARRY_VERSION,
                    "available": False,
                    "reason": "disabled_for_measurement",
                    "candidate_count": 0,
                    "needs_confirmation_count": 0,
                    "reason_counts": {},
                    "previous_run_id": None,
                }

            def decision_for(self, kind, fingerprint):
                return None

        toggle = {"without": False}

        def _dispatch(*args, **kwargs):
            if toggle["without"]:
                return _EmptyPlan()
            return original(*args, **kwargs)

        monkeypatch.setattr(
            contract_module, "plan_previous_decisions", _dispatch
        )

        # Warm both paths so the comparison measures the carry projection, not
        # first-use imports or database page cache population.
        build_review_contract(db, current)
        toggle["without"] = True
        build_review_contract(db, current)
        toggle["without"] = False
        build_review_contract(db, current)

        added: list[float] = []
        contract: dict | None = None
        for iteration in range(7):
            if iteration % 2:
                toggle["without"] = False
                started = time.perf_counter()
                contract = build_review_contract(db, current)
                with_seconds = time.perf_counter() - started
                toggle["without"] = True
                started = time.perf_counter()
                build_review_contract(db, current)
                without_seconds = time.perf_counter() - started
            else:
                toggle["without"] = True
                started = time.perf_counter()
                build_review_contract(db, current)
                without_seconds = time.perf_counter() - started
                toggle["without"] = False
                started = time.perf_counter()
                contract = build_review_contract(db, current)
                with_seconds = time.perf_counter() - started
            added.append((with_seconds - without_seconds) * 1000.0)

        assert contract is not None
        assert contract["review_carry"]["candidate_count"] == 3000
        median_ms = statistics.median(added)
        p90_ms = _percentile(added, 90.0)
        max_ms = max(added)
        print(
            "review_carry 3000-finding added latency over 7 pairs: "
            f"median={median_ms:.1f} ms, p90={p90_ms:.1f} ms, max={max_ms:.1f} ms"
        )
        assert median_ms < 300.0
        assert max_ms < 1000.0
    finally:
        db.close()


def test_candidate_stays_unreviewed_in_contract_even_with_many_candidates(ws):
    _write_corpus(ws.src)
    run_a = _run(ws)
    for rule_id in ("R-A1", "R-D1", "R-E1"):
        _review(ws, run_a, _finding(ws, run_a, rule_id), "accepted")
    run_b = _run(ws)
    _link(ws, run_b, run_a)
    contract = build_review_contract(ws.db, run_b)
    decisions = [
        f.get("previous_decision") for f in contract["findings"]
    ]
    assert contract["review_carry"]["candidate_count"] == 1  # R-A1 only
    assert contract["review_carry"]["needs_confirmation_count"] == 2
    assert all(
        f["review_status"] == "unreviewed"
        for f in contract["findings"]
        if f.get("previous_decision") is not None
    )
    assert any(d is not None and d["classification"] == "candidate" for d in decisions)
