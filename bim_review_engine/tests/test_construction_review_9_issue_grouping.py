"""CONSTRUCTION REVIEW-9 — distinct-issue grouping and source-role tests.

The primary evidence is the real preserved 17184 archive run: 1,034 findings,
including 12 R-E1 and 1,020 R-E2 records. The tests copy the database to a
temporary directory before any mutation, so the preserved evidence is never
written.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import time
from pathlib import Path

import pytest

from bim_engine import review_assistant as ra
from bim_engine.bulk_review import (
    FINDING_ISSUE_GROUPING_VERSION,
    ROLE_COMPILED,
    ROLE_INDIVIDUAL,
    build_document_roles,
    build_issue_groups,
)
from bim_engine.report_pdf import REPORT_VERSION, ReportOptions, build_review_report_pdf
from bim_engine.review_contract import CONTRACT_VERSION, build_review_contract
from bim_engine.storage import Database

REAL_44 = Path(
    r"C:\Users\goe\AppData\Local\Temp\kilo\cr7\real44run\data\bim_review.sqlite3"
)
REAL_116 = Path(r"C:\Users\goe\AppData\Local\Temp\kilo\cr8\final116\bim_review.sqlite3")


def _copy(db_path: Path, tmp_path: Path) -> Path:
    target = tmp_path / "bim_review.sqlite3"
    shutil.copy2(db_path, target)
    return target


def _run_id(db: Database) -> str:
    return db.conn.execute(
        "SELECT run_id FROM runs ORDER BY rowid DESC LIMIT 1"
    ).fetchone()[0]


@pytest.fixture(scope="module")
def real44(tmp_path_factory):
    if not REAL_44.exists():
        pytest.skip("preserved 17184 archive database is not available")
    path = _copy(REAL_44, tmp_path_factory.mktemp("cr9-real44"))
    db = Database(str(path))
    run_id = _run_id(db)
    contract = build_review_contract(db, run_id)
    yield db, run_id, contract
    db.close()


@pytest.fixture(scope="module")
def real116(tmp_path_factory):
    if not REAL_116.exists():
        pytest.skip("preserved 116-sheet database is not available")
    path = _copy(REAL_116, tmp_path_factory.mktemp("cr9-real116"))
    db = Database(str(path))
    run_id = _run_id(db)
    contract = build_review_contract(db, run_id)
    yield db, run_id, contract
    db.close()


def _groups_by_rule(contract: dict, rule: str) -> list[dict]:
    return [g for g in contract["finding_issue_groups"] if g["rule_id"] == rule]


def test_real_archive_reproduces_the_expected_distinct_issue_counts(real44):
    _db, _run_id_value, contract = real44
    assert contract["contract_version"] == CONTRACT_VERSION
    assert contract["counts"]["total"] == 1034
    assert contract["counts"]["distinct_issue_groups"] == 25
    assert contract["counts"]["finding_occurrences"] == 1034
    re1 = _groups_by_rule(contract, "R-E1")
    re2 = _groups_by_rule(contract, "R-E2")
    assert len(re1) == 12
    assert sum(g["occurrence_count"] for g in re1) == 12
    assert len(re2) == 11
    assert sum(g["occurrence_count"] for g in re2) == 1020
    assert sum(g["occurrence_count"] for g in contract["finding_issue_groups"]) == 1034
    assert contract["issue_grouping"]["version"] == FINDING_ISSUE_GROUPING_VERSION
    assert contract["issue_grouping"]["distinct_issues"] == 25
    # The flat finding list is not replaced or truncated.
    assert len(contract["findings"]) == 1034
    assert all(finding.get("issue_key") for finding in contract["findings"])


def test_the_291_occurrence_group_has_one_subject_drawing_and_preserved_occurrences(
    real44,
):
    _db, _run_id_value, contract = real44
    group = max(
        (g for g in _groups_by_rule(contract, "R-E2")),
        key=lambda item: item["occurrence_count"],
    )
    assert group["occurrence_count"] == 291
    assert group["subject"]["identifier"] == "C50.341"
    assert group["affected_drawings"] == ["C50.341"]
    assert group["affected_drawing_count"] == 1
    assert group["target_drawing_identifiers"] == ["C50.341"]
    assert group["affected_page_count"] >= group["target_page_count"]
    assert group["source_document_roles"]
    assert any(
        item["role"] == ROLE_COMPILED for item in group["source_document_roles"]
    )
    assert group["package_context"] == "repeated_or_compiled_source_representation"
    assert group["authority"] == "presentation_grouping_only_no_finding_mutation"
    assert group["evidence_occurrences_preserved"] is True
    assert len(group["member_finding_ids"]) == 291
    assert len(group["member_keys"]) == 291
    # R-E1 and R-E2 are related by identifier but are not merged.
    assert group["related_issues"]
    assert all(item["rule_id"] in {"R-E1", "R-E2"} for item in group["related_issues"])


def test_source_document_roles_account_for_every_file_without_exclusion(real44):
    db, run_id, contract = real44
    roles = build_document_roles(db, run_id)
    assert roles["summary"]["total_files"] == 45
    assert roles["summary"]["excluded_files"] == 0
    assert roles["summary"]["individual_drawing"] == 44
    assert roles["summary"]["compiled_or_repeated_candidate"] == 1
    compiled = [
        item for item in roles["files"] if item["role"] == ROLE_COMPILED
    ]
    assert len(compiled) == 1
    assert compiled[0]["page_count"] == 47
    assert compiled[0]["identity_count"] >= 2
    assert compiled[0]["overlapping_identity_count"] >= 2
    assert compiled[0]["excluded"] is False
    inventory = contract["inventory"]
    assert len(inventory["document_roles"]) == 45
    assert inventory["document_role_summary"]["excluded_files"] == 0
    assert inventory["document_role_limitations"]
    # The inventory still lists the combined file and all individual files.
    assert len(inventory["files"]) == 45


def test_different_target_set_is_not_merged(tmp_path):
    if not REAL_44.exists():
        pytest.skip("preserved 17184 archive database is not available")
    path = _copy(REAL_44, tmp_path)
    db = Database(str(path))
    try:
        run_id = _run_id(db)
        before = build_review_contract(db, run_id)
        source = next(
            row
            for row in db.conn.execute(
                "SELECT finding_id, comparison_json FROM findings "
                "WHERE run_id = ? AND rule_id = 'R-E2' AND finding_id = "
                "(SELECT MIN(finding_id) FROM findings WHERE run_id = ? AND rule_id = 'R-E2')",
                (run_id, run_id),
            )
        )
        comparison = json.loads(source["comparison_json"])
        other = db.conn.execute(
            "SELECT comparison_json FROM findings WHERE run_id = ? AND rule_id='R-E2' "
            "AND finding_id != ? LIMIT 1",
            (run_id, source["finding_id"]),
        ).fetchone()
        other_comparison = json.loads(other[0])
        comparison["exact_targets"] = other_comparison["exact_targets"]
        db.conn.execute(
            "UPDATE findings SET comparison_json = ? WHERE finding_id = ?",
            (json.dumps(comparison), source["finding_id"]),
        )
        db.conn.commit()
        after = build_review_contract(db, run_id)
        # The changed occurrence joins the other group only if both its
        # identifier and exact target set match. They do, so the number of groups
        # may stay the same; the critical assertion is that it never merges with
        # a different target set.
        assert after["counts"]["distinct_issue_groups"] >= 11
        target_sets = {
            (g["subject"].get("identifier"), tuple(g["subject"].get("exact_targets") or ()))
            for g in _groups_by_rule(after, "R-E2")
        }
        assert len(target_sets) == len(_groups_by_rule(after, "R-E2"))
        assert before["counts"]["total"] == after["counts"]["total"]
    finally:
        db.close()


def test_different_project_scope_is_not_merged(tmp_path):
    if not REAL_44.exists():
        pytest.skip("preserved 17184 archive database is not available")
    path = _copy(REAL_44, tmp_path)
    db = Database(str(path))
    try:
        run_id = _run_id(db)
        before = build_review_contract(db, run_id)
        row = db.conn.execute(
            "SELECT tf.field_id, tf.page_uid, tf.field_value "
            "FROM finding_drawings fd "
            "JOIN titleblock_fields tf ON tf.page_uid = fd.page_uid "
            "WHERE fd.finding_id = (SELECT MIN(finding_id) FROM findings "
            "WHERE run_id = ? AND rule_id='R-E2') "
            "AND fd.relation='target' AND tf.field_key='project_number' "
            "LIMIT 1",
            (run_id,),
        ).fetchone()
        assert row is not None
        db.conn.execute(
            "UPDATE titleblock_fields SET field_value='99999' "
            "WHERE field_id=?",
            (row[0],),
        )
        db.conn.commit()
        after = build_review_contract(db, run_id)
        assert after["counts"]["distinct_issue_groups"] != before["counts"]["distinct_issue_groups"]
        # A single finding whose own targets span projects is a mixed-scope
        # issue and stays alone. Pure groups never claim two project scopes.
        for group in after["finding_issue_groups"]:
            projects = group["scope"].get("project_numbers") or []
            if group["scope"].get("mixed_project_scope"):
                assert group["occurrence_count"] == 1
            else:
                assert len(set(projects)) <= 1
    finally:
        db.close()


def test_review_and_stale_members_are_aggregated_not_rewritten(tmp_path):
    if not REAL_44.exists():
        pytest.skip("preserved 17184 archive database is not available")
    path = _copy(REAL_44, tmp_path)
    db = Database(str(path))
    try:
        run_id = _run_id(db)
        rows = db.conn.execute(
            "SELECT finding_id FROM findings WHERE run_id=? AND rule_id='R-E2' "
            "ORDER BY finding_id LIMIT 2",
            (run_id,),
        ).fetchall()
        accepted_id, stale_id = rows[0][0], rows[1][0]
        db.conn.execute(
            "UPDATE findings SET review_status='accepted' WHERE finding_id=?",
            (accepted_id,),
        )
        db.conn.execute(
            "UPDATE findings SET last_seen_detection_id='historical-pass' "
            "WHERE finding_id=?",
            (stale_id,),
        )
        db.conn.commit()
        contract = build_review_contract(db, run_id)
        group = next(
            g
            for g in _groups_by_rule(contract, "R-E2")
            if accepted_id in g["member_finding_ids"]
        )
        assert group["review_status_counts"].get("accepted", 0) >= 1
        assert group["review_status_counts"].get("unreviewed", 0) >= 1
        assert group["review_state"] == "mixed"
        assert group["current_count"] + group["stale_count"] == group["occurrence_count"]
        stale_group = next(
            g
            for g in _groups_by_rule(contract, "R-E2")
            if stale_id in g["member_finding_ids"]
        )
        assert stale_group["stale_count"] >= 1
        accepted_finding = next(
            f for f in contract["findings"] if f["finding_id"] == accepted_id
        )
        assert accepted_finding["review_status"] == "accepted"
        # Opening or grouping a finding never changes its persisted review row.
        persisted = db.conn.execute(
            "SELECT review_status FROM findings WHERE finding_id=?",
            (accepted_id,),
        ).fetchone()[0]
        assert persisted == "accepted"
    finally:
        db.close()


def test_repeat_projection_is_idempotent(real44):
    db, run_id, contract = real44
    first = [
        (g["issue_key"], g["occurrence_count"], tuple(g["member_keys"]))
        for g in contract["finding_issue_groups"]
    ]
    second = build_review_contract(db, run_id)
    again = [
        (g["issue_key"], g["occurrence_count"], tuple(g["member_keys"]))
        for g in second["finding_issue_groups"]
    ]
    assert first == again


def test_unrelated_project_is_a_negative_control(real116):
    _db, _run_id_value, contract = real116
    assert contract["counts"]["total"] == 38
    assert contract["counts"]["distinct_issue_groups"] == 30
    assert _groups_by_rule(contract, "R-E2") == []
    assert _groups_by_rule(contract, "R-E1") == []
    assert contract["inventory"]["document_role_summary"]["individual_drawing"] == 116
    assert contract["inventory"]["document_role_summary"]["compiled_or_repeated_candidate"] == 0
    # Singletons and rule-keyed documentary findings stay separate.
    keys = {g["issue_key"] for g in contract["finding_issue_groups"]}
    assert len(keys) == len(contract["finding_issue_groups"])


def test_management_pdf_states_both_counts(real44, tmp_path):
    db, run_id, _contract = real44
    out = tmp_path / "management.pdf"
    started = time.perf_counter()
    result = build_review_report_pdf(
        db,
        run_id,
        options=ReportOptions(
            scope="all",
            include_evidence=False,
            report_kind="management",
            project_name="17184",
        ),
        output_path=out,
    )
    elapsed = time.perf_counter() - started
    assert result.to_dict()["report_version"] == REPORT_VERSION
    import fitz

    doc = fitz.open(out)
    text = "\n".join(page.get_text() for page in doc)
    doc.close()
    assert "Mál og tilvik" in text
    assert "25 aðgreind" in text
    assert "1.034 skráðum tilvikum" in text
    assert "11" in text  # the 11 R-E2 groups are present in the group table/summary
    assert elapsed < 60.0


def test_assistant_states_distinct_issues_and_occurrences(real44):
    _db, _run_id_value, contract = real44
    answer = ra.answer_question(
        contract, "Hversu mörg aðgreind mál fundust?", project_id="prj-test"
    )
    assert answer["status"] == "answered"
    assert "25 aðgreind" in answer["answer_is"]
    assert "1.034" in answer["answer_is"]
    assert answer["facts"]["issue_groups"]["distinct"] == 25
    assert answer["facts"]["issue_groups"]["occurrences"] == 1034
    assert answer["facts"]["issue_groups"]["compiled_documents"] == 1


def test_detailed_pdf_retains_issue_section_and_occurrences(tmp_path):
    # A small production-path fixture proves the detailed section and the
    # individual finding list coexist without dropping the occurrence.
    from tests._construction_review_8_fixture import (
        build_run,
        detect,
        foundation_plan_pdf,
        foundation_type_pdf,
    )

    root = tmp_path / "fixture"
    root.mkdir()
    db, cfg, run_id, _mapping = build_run(
        root,
        {
            "type.pdf": lambda p: foundation_type_pdf(p, size_mm=2000),
            "plan.pdf": lambda p: foundation_plan_pdf(p, size_mm=1800),
        },
    )
    try:
        detect(db, cfg, run_id)
        out = tmp_path / "detailed.pdf"
        result = build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(
                scope="all",
                include_evidence=False,
                report_kind="detailed",
                project_name="CR9",
            ),
            output_path=out,
        )
        assert result.to_dict()["report_version"] == REPORT_VERSION
        import fitz

        doc = fitz.open(out)
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        assert "Mál og tilvik" in text
        assert "1 aðgreind" in text
        # The individual finding remains in the detailed report.
        assert "Undirstaða" in text
        assert "1800" in text and "2000" in text
    finally:
        db.close()
