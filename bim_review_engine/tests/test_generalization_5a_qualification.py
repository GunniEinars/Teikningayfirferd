
import json
import sqlite3
from pathlib import Path

import pytest

from bim_engine import drafter_pilot as q
from bim_engine.storage import Database


def _full(seed: str) -> str:
    import hashlib
    return hashlib.sha256(seed.encode()).hexdigest()


def _minimal_db(path: Path) -> Database:
    db = Database(path)
    db.conn.executescript(
        """
        CREATE TABLE runs (run_id TEXT PRIMARY KEY, status TEXT);
        CREATE TABLE run_files (run_file_id INTEGER PRIMARY KEY, run_id TEXT, rel_path TEXT, sha256 TEXT, page_count INTEGER);
        CREATE TABLE run_pages (page_uid TEXT, run_id TEXT, run_file_id INTEGER, page_index INTEGER);
        CREATE TABLE pages (page_uid TEXT PRIMARY KEY, width_pt REAL, height_pt REAL, rotation INTEGER);
        CREATE TABLE drawing_identities (run_id TEXT, evidence_json TEXT);
        CREATE TABLE drawing_views (view_key TEXT, run_id TEXT, page_uid TEXT, heading TEXT, heading_bbox_json TEXT, scope_kind TEXT, scale_status TEXT);
        CREATE TABLE dimension_annotations (annotation_key TEXT, run_id TEXT, page_uid TEXT, status TEXT, printed_value REAL, property_name TEXT, text_bbox_json TEXT, evidence_json TEXT, identity_scope TEXT, stage TEXT);
        CREATE TABLE "references" (reference_id INTEGER PRIMARY KEY, run_id TEXT, page_uid TEXT, reference_type TEXT, raw_identifier TEXT, normalized_identifier TEXT, resolved_target_page_uid TEXT, resolution_status TEXT, x0 REAL, y0 REAL, x1 REAL, y1 REAL, marker_id INTEGER);
        CREATE TABLE markers (marker_id INTEGER PRIMARY KEY, marker_label TEXT, marker_kind TEXT, x0 REAL, y0 REAL, x1 REAL, y1 REAL);
        CREATE TABLE visual_comparisons (comparison_id INTEGER PRIMARY KEY, run_id TEXT, source_page_uid TEXT, target_page_uid TEXT, source_value REAL, target_value REAL, comparison_state TEXT, deterministic_json TEXT);
        CREATE TABLE findings (finding_id INTEGER PRIMARY KEY, run_id TEXT, category TEXT, severity TEXT, review_status TEXT);
        CREATE TABLE visual_findings (visual_finding_id INTEGER PRIMARY KEY, run_id TEXT, review_status TEXT);
        """
    )
    db.conn.execute("INSERT INTO runs VALUES ('run-1', 'completed')")
    db.conn.execute("INSERT INTO run_files VALUES (1, 'run-1', 'a.pdf', 'sha-a', 1)")
    db.conn.execute("INSERT INTO run_files VALUES (2, 'run-1', 'b.pdf', 'sha-b', 1)")
    db.conn.execute("INSERT INTO run_files VALUES (3, 'run-1', 'c.pdf', 'sha-c', 1)")
    db.conn.execute("INSERT INTO run_files VALUES (4, 'run-1', 'd.pdf', 'sha-d', 1)")
    db.conn.execute("INSERT INTO run_pages VALUES ('s1', 'run-1', 1, 1)")
    db.conn.execute("INSERT INTO run_pages VALUES ('t1', 'run-1', 2, 1)")
    db.conn.execute("INSERT INTO run_pages VALUES ('s2', 'run-1', 3, 1)")
    db.conn.execute("INSERT INTO run_pages VALUES ('t2', 'run-1', 4, 1)")
    for uid in ('s1', 't1', 's2', 't2'):
        db.conn.execute("INSERT INTO pages VALUES (?, 1000, 800, 0)", (uid,))
    db.conn.execute(
        "INSERT INTO drawing_identities VALUES ('run-1', ?)",
        (json.dumps({'source_sha256': 'abc'}),),
    )
    return db


def _asset(db: Database) -> dict:
    source_ann = _full('ann-source')
    target_ann = _full('ann-target')
    source_view = _full('view-source')
    target_view = _full('view-target')
    nav_target_view = _full('view-nav-target')
    db.conn.execute(
        "INSERT INTO drawing_views VALUES (?, 'run-1', 's1', '0', NULL, 'general', 'ok')",
        (source_view,),
    )
    db.conn.execute(
        "INSERT INTO drawing_views VALUES (?, 'run-1', 't1', '1', NULL, 'general', 'ok')",
        (target_view,),
    )
    db.conn.execute(
        "INSERT INTO drawing_views VALUES (?, 'run-1', 't2', '1 SNIÐ', NULL, 'detail', 'ok')",
        (nav_target_view,),
    )
    db.conn.execute(
        "INSERT INTO dimension_annotations VALUES (?, 'run-1', 's1', 'supported', 2000, 'marked_element_extent', '[10,20,30,40]', '{}', 'type_level', 'D')",
        (source_ann,),
    )
    db.conn.execute(
        "INSERT INTO dimension_annotations VALUES (?, 'run-1', 't1', 'supported', 2000, 'marked_element_extent', '[10,20,30,40]', '{}', 'type_level', 'D')",
        (target_ann,),
    )
    db.conn.execute(
        "INSERT INTO markers VALUES (1, '1', 'callout', 100, 200, 120, 220)"
    )
    db.conn.execute(
        "INSERT INTO \"references\" VALUES (1, 'run-1', 's2', 'callout_target', 'C50.001', 'C50.001', 't2', 'resolved_unique', 50, 60, 150, 80, 1)"
    )
    payload = {
        'element_identifier': 'TYPELEVEL:U1',
        'property_name': 'marked_element_extent',
        'direction': 'horizontal',
        'scope': 'type_level',
        'comparison_state': 'comparable_equal',
        'provenance_class': 'deterministic_native_advisory',
        'evidence_authority': 'native_mark_association_candidate',
        'correspondence_basis': 'printed_element_mark+dimension_line_association',
        'source': {'evidence_geometry': {
            'annotation_key': source_ann, 'text_bbox': [10,20,30,40],
            'mark_bbox': [8,18,32,42], 'declared_scale': 50}},
        'target': {'evidence_geometry': {
            'annotation_key': target_ann, 'text_bbox': [10,20,30,40],
            'mark_bbox': [8,18,32,42], 'declared_scale': 50}},
    }
    db.conn.execute(
        "INSERT INTO visual_comparisons VALUES (1, 'run-1', 's1', 't1', 2000, 2000, 'comparable_equal', ?)",
        (json.dumps(payload),),
    )
    db.conn.execute(
        "INSERT INTO findings VALUES (1, 'run-1', 'drawing_set_consistency', 'inquiry', 'unreviewed')"
    )
    return {
        'version': '1.0.0',
        'package_sha256': 'pkg-sha',
        'source_set': {'combined_source_sha256': q.sha256_text('abc')},
        'source_set_sha256': q.sha256_text('abc'),
        'engine_versions': q.current_engine_versions(),
        'tasks': [
            {
                'task_id': 'G5-Q1',
                'origin_case_id': 'G4H-Q1',
                'kind': 'comparison',
                'title_is': 'X',
                'question_is': 'Hvað segja gögnin?',
                'review_intent': 'x',
                'source': {'sheet': 'SHEET-001', 'view_key': q.short(source_view),
                           'evidence_bbox': [10,20,30,40], 'mark_bbox': [8,18,32,42],
                           'annotation_key': q.short(source_ann)},
                'target': {'sheet': 'SHEET-002', 'view_key': q.short(target_view),
                           'evidence_bbox': [10,20,30,40], 'mark_bbox': [8,18,32,42],
                           'annotation_key': q.short(target_ann)},
                'engine_conclusion': {
                    **payload,
                    'source': {'sheet': 'SHEET-001', 'view_key': q.short(source_view),
                               'evidence_bbox': [10,20,30,40], 'mark_bbox': [8,18,32,42],
                               'annotation_key': q.short(source_ann)},
                    'target': {'sheet': 'SHEET-002', 'view_key': q.short(target_view),
                               'evidence_bbox': [10,20,30,40], 'mark_bbox': [8,18,32,42],
                               'annotation_key': q.short(target_ann)},
                    'source_value': 2000, 'target_value': 2000,
                    'source_unit': 'mm', 'target_unit': 'mm',
                    'source_scale': 50, 'target_scale': 50,
                },
                'engine_authority': {'type_level_not_physical_instance': True,
                                     'comparison_record_written': True,
                                     'finding_written': False},
                'missing_evidence': ['Engin staðfesting á sama líkamlega einstakling.'],
            },
            {
                'task_id': 'G5-Q2',
                'origin_case_id': 'G4H-Q2',
                'kind': 'navigation',
                'title_is': 'Y',
                'question_is': 'Hvað þarf til að staðfesta leiðsögn?',
                'review_intent': 'y',
                'source': {'sheet': 'SHEET-003', 'view_key': None,
                           'evidence_bbox': [50,60,150,80], 'marker_bbox': [100,200,120,220]},
                'target': {'sheet': 'SHEET-004', 'view_key': q.short(nav_target_view)},
                'engine_conclusion': {
                    'printed_marker_label': '1',
                    'relationship_status': 'admitted',
                    'target_view_status': 'resolved_unique',
                },
                'engine_authority': {'scope': 'navigation'},
                'missing_evidence': [],
            },
        ],
        'trials': [
            {'task_id': 'G5-T1', 'origin_case_id': 'G4H-Q1', 'pair': 'P1',
             'mode': 'manual', 'order': 1, 'manual_first': True,
             'question_is': 'Hvað segja gögnin?', 'source': {}, 'target': {}},
            {'task_id': 'G5-T2', 'origin_case_id': 'G4H-Q1', 'pair': 'P1',
             'mode': 'assisted', 'order': 2, 'manual_first': True,
             'question_is': 'Hvað segja gögnin?', 'source': {}, 'target': {}},
        ],
    }


def _evaluated(tmp_path):
    db = _minimal_db(tmp_path / "q.sqlite3")
    asset = _asset(db)
    evaluated = q.evaluate_run(db, 'run-1', asset)
    return db, asset, evaluated


def test_neutral_payload_never_contains_the_engine_conclusion(tmp_path):
    db, asset, evaluated = _evaluated(tmp_path)
    try:
        assert evaluated['available'] is True
        for task in evaluated['tasks']:
            assert task['evidence_status'] == 'available'
            assert 'engine_conclusion' not in json.dumps(task)
            assert 'engine_authority' not in json.dumps(task)
        assert q.interpretation(db, 'run-1', 'G5-Q1', asset)['engine_interpretation'][
            'comparison_state'
        ] == 'comparable_equal'
    finally:
        db.close()


def test_source_set_mismatch_fails_closed(tmp_path):
    db, asset, _ = _evaluated(tmp_path)
    try:
        asset = json.loads(json.dumps(asset))
        asset['source_set']['combined_source_sha256'] = '0' * 64
        result = q.evaluate_run(db, 'run-1', asset)
        assert result['available'] is False
        assert all(task['can_save'] is False for task in result['tasks'])
        assert any('upprunasafn' in reason for reason in result['reasons'])
    finally:
        db.close()


def _decision_payload(asset, task, **overrides):
    payload = {
        'run_id': 'run-1',
        'source_set_sha256': q.sha256_text('abc'),
        'package_sha256': asset['package_sha256'],
        'engine_provenance_sha256': task['engine_provenance_sha256'],
        'reviewer_role': 'technical drafter',
        'reviewer_label': 'R1',
        'reviewer_session': 'S1',
        'decision': 'valid',
        'reviewer_confidence': 4,
        'rationale_is': 'Rökstuðningur yfirferðarmanns er hér.',
        'engineering_interpretation_is': 'Þetta er raunveruleg túlkun.',
        'missing_evidence_observed': 'Vantar staðfestingu.',
        'feature_requests': [],
        'assistance_quality': 'useful',
        'observed': {
            'decision_seconds': 10,
            'source_lookup_seconds': 3,
            'timing_basis': 'application_observed',
        },
    }
    payload.update(overrides)
    return payload


def test_decision_dedup_supersession_and_human_count(tmp_path):
    db, asset, evaluated = _evaluated(tmp_path)
    decisions = tmp_path / "decisions.jsonl"
    task = evaluated['task_by_id']['G5-Q1']
    try:
        first = q.record_decision(
            db, 'run-1', 'G5-Q1', _decision_payload(asset, task),
            decisions_path=decisions, reviewer_identity='LOCAL\\tester', asset=asset)
        assert first['written'] is True
        assert first['record_class'] == 'human_qualification'
        assert first['attribution'] == 'self_declared'

        repeat = q.record_decision(
            db, 'run-1', 'G5-Q1', _decision_payload(asset, task),
            decisions_path=decisions, reviewer_identity='LOCAL\\tester', asset=asset)
        assert repeat['unchanged'] is True

        with pytest.raises(q.QualificationValidationError):
            q.record_decision(
                db, 'run-1', 'G5-Q1',
                _decision_payload(asset, task, rationale_is='Önnur röksemd hér.'),
                decisions_path=decisions, reviewer_identity='LOCAL\\tester', asset=asset)

        corrected = q.record_decision(
            db, 'run-1', 'G5-Q1',
            _decision_payload(
                asset, task, rationale_is='Önnur röksemd hér.',
                supersedes_reason='Fyrri röksemd var byggð á röngum forsendum.'),
            decisions_path=decisions, reviewer_identity='LOCAL\\tester', asset=asset)
        assert corrected['written'] is True
        assert corrected['supersedes'] == first['record_id']

        records = q.load_records(decisions)
        status = q.task_status(records, evaluated['tasks'], q.sha256_text('abc'))
        assert status['completed'] == 1
        assert status['by_task']['G5-Q1']['completed'] is True
    finally:
        db.close()


def test_draft_does_not_count_as_completed_and_confidential_text_is_refused(tmp_path):
    db, asset, evaluated = _evaluated(tmp_path)
    decisions = tmp_path / "decisions.jsonl"
    task = evaluated['task_by_id']['G5-Q2']
    try:
        draft = q.record_draft(
            db, 'run-1', 'G5-Q2',
            {
                **_decision_payload(asset, task),
                'form': {'decision': None, 'rationale_is': 'Byrjun á skoðun.'},
            },
            decisions_path=decisions, reviewer_identity='LOCAL\\tester', asset=asset)
        assert draft['written'] is True
        records = q.load_records(decisions)
        status = q.task_status(records, evaluated['tasks'], q.sha256_text('abc'))
        assert status['completed'] == 0
        assert status['drafts'] == 1

        with pytest.raises(q.QualificationValidationError):
            q.record_decision(
                db, 'run-1', 'G5-Q2',
                _decision_payload(
                    asset, task, rationale_is='Sjá C10.031.pdf á blaðinu.'),
                decisions_path=decisions, reviewer_identity='LOCAL\\tester', asset=asset)
    finally:
        db.close()


def test_synthetic_and_human_records_are_counted_separately(tmp_path):
    db, asset, evaluated = _evaluated(tmp_path)
    decisions = tmp_path / "decisions.jsonl"
    task = evaluated['task_by_id']['G5-Q1']
    try:
        q.record_decision(
            db, 'run-1', 'G5-Q1', _decision_payload(asset, task),
            decisions_path=decisions, reviewer_identity='LOCAL\\tester',
            asset=asset, record_class='synthetic_test', capture_channel='synthetic_bridge_test')
        summary = q.export_summary(db, 'run-1', decisions_path=decisions, asset=asset)
        assert summary['coverage']['completed_human_decisions'] == 0
        assert summary['coverage']['synthetic_decisions_excluded'] == 1
        assert summary['status'] == 'pending_human_reviewer'
    finally:
        db.close()


def test_trial_pair_difference_only_when_both_sides_observed(tmp_path):
    db, asset, evaluated = _evaluated(tmp_path)
    decisions = tmp_path / "decisions.jsonl"
    try:
        base = {
            'run_id': 'run-1',
            'source_set_sha256': q.sha256_text('abc'),
            'package_sha256': asset['package_sha256'],
            'engine_provenance_sha256': evaluated['task_by_id']['G5-Q1'][
                'engine_provenance_sha256'
            ],
            'reviewer_role': 'technical drafter',
            'reviewer_label': 'R1',
            'reviewer_session': 'S1',
            'source_lookup_seconds': 2,
            'navigation_steps': 1,
            'decision': 'valid',
            'correctness_judgment': 'correct',
            'task_supported': True,
            'timing_basis': 'application_observed',
            'memory_reuse_warning_acknowledged': True,
        }
        q.record_trial(
            db, 'run-1', 'G5-T1',
            {**base, 'mode': 'manual', 'task_seconds': 100},
            decisions_path=decisions, reviewer_identity='LOCAL\\tester', asset=asset)
        summary = q.export_summary(db, 'run-1', decisions_path=decisions, asset=asset)
        pair = summary['manual_vs_assisted']['task_pairs'][0]
        assert pair['manual'] is not None
        assert pair['assisted'] is None
        assert pair['observed_task_seconds_difference'] is None
        assert summary['manual_vs_assisted']['time_saving_claimed'] is False
    finally:
        db.close()


def test_findings_reconciliation_separates_drawing_set_from_dimension(tmp_path):
    db, _, _ = _evaluated(tmp_path)
    try:
        result = q.findings_reconciliation(db.conn, 'run-1')
        assert result['stored_findings_total'] == 1
        assert result['drawing_set_consistency_inquiries'] == 1
        assert result['dimension_findings'] == 0
        assert 'not a clean engineering review' in result['note']
    finally:
        db.close()
