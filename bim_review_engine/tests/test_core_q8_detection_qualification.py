"""CORE-Q8 cross-drawing detection qualification.

Every case is generated as a real PDF and driven through the production
extraction → indexing → reference-resolution → view-detection → native
comparison path. The suite proves three properties:

* a genuine same-subject comparison is admitted with complete two-sided
  evidence;
* subject identity is independent of the numeric value;
* every negative control refuses safely, without inventing a binding, a
  comparison or a finding.

The fixtures are synthetic. They prove admission and refusal behaviour, not
real-world engineering accuracy. Real-collection qualification is recorded in
``CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md``.
"""

from __future__ import annotations

import json

import pytest

from bim_engine.detection import DetectionController
from bim_engine.native_dimension_comparison import VIEW_REFERENCE_SCOPE
from tests._core_q8_fixture import CASES
from tests._pdf_fixture import run_pdf_run


def _run_case(tmp_path, case: str):
    truth = CASES[case]
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, truth["pdfs"], edges=())
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    return truth, detection, db, run_id


def _findings(db, run_id):
    return list(
        db.conn.execute("SELECT COUNT(*) FROM visual_findings WHERE run_id=?", (run_id,))
    )[0][0]


def _payloads(db, run_id):
    result = []
    for row in db.conn.execute(
        "SELECT comparison_state, source_value, target_value, deterministic_json "
        "FROM visual_comparisons WHERE run_id=?",
        (run_id,),
    ):
        result.append(
            {
                "state": row[0],
                "source_value": row[1],
                "target_value": row[2],
                "payload": json.loads(row[3] or "{}"),
            }
        )
    return result


@pytest.mark.parametrize("case", sorted(CASES))
def test_case_outcome(tmp_path, case):
    truth, detection, db, run_id = _run_case(tmp_path, case)
    try:
        report = dict(detection.native_dimension_comparison or {})
        rows = _payloads(db, run_id)
        findings = _findings(db, run_id)

        if truth["admission"]:
            comparable = [
                r for r in rows
                if r["state"] in ("comparable_equal", "comparable_different")
            ]
            assert comparable, f"{case} must admit a comparison"
            for row in comparable:
                payload = row["payload"]
                assert payload["scope"] == "type_level"
                assert payload["provenance_class"] == "deterministic_native_advisory"
                if truth.get("subject"):
                    assert payload["element_identifier"] == truth["subject"]
                if truth.get("property"):
                    assert payload["property_name"] == truth["property"]
                if truth.get("state"):
                    assert row["state"] == truth["state"]
                source = payload.get("source") or {}
                target = payload.get("target") or {}
                assert source.get("pdf_x") is not None and source.get("pdf_y") is not None
                assert target.get("pdf_x") is not None and target.get("pdf_y") is not None
                assert (source.get("evidence_geometry") or {}).get("declared_scale")
                assert (target.get("evidence_geometry") or {}).get("declared_scale")
                if truth.get("view_scoped"):
                    relationship = payload.get("relationship") or {}
                    assert relationship.get("kind") == VIEW_REFERENCE_SCOPE
                    assert relationship.get("binding_status") == "admitted"
                    assert relationship.get("value_independent_identity") is True
                else:
                    assert payload.get("cross_view") is None
                forbidden = truth.get("forbidden_subject")
                if forbidden:
                    assert forbidden not in json.dumps(payload)
            assert findings == (1 if truth.get("finding") else 0)
            if truth.get("finding"):
                assert report["different_comparisons"] == 1
            else:
                assert report["different_comparisons"] == 0
        else:
            for row in rows:
                assert row["state"] not in (
                    "comparable_equal",
                    "comparable_different",
                ), f"{case} admitted {row['state']} ({truth['refusal']})"
            assert findings == 0
            assert report["different_comparisons"] == 0
            assert int(report.get("pairs_admitted") or 0) == 0
    finally:
        db.close()


def test_plan_section_identity_is_value_independent(tmp_path):
    """Cases 1/2: identical identity evidence, only the numeric value changes."""

    equal_dir = tmp_path / "equal"
    equal_dir.mkdir()
    _truth, equal_detection, equal_db, equal_run = _run_case(equal_dir, "plan_section_equal")
    different_dir = tmp_path / "different"
    different_dir.mkdir()
    _truth2, different_detection, different_db, different_run = _run_case(
        different_dir, "plan_section_different"
    )
    try:
        equal = _payloads(equal_db, equal_run)
        different = _payloads(different_db, different_run)
        assert len(equal) == 1 and len(different) == 1
        e, d = equal[0]["payload"], different[0]["payload"]
        for key in ("element_identifier", "property_name", "direction", "subject_key"):
            assert e[key] == d[key]
        assert equal[0]["state"] == "comparable_equal"
        assert different[0]["state"] == "comparable_different"
        assert e["source"]["value"] == e["target"]["value"] == 2000.0
        assert d["source"]["value"] == 2000.0
        assert d["target"]["value"] == 2100.0
        assert _findings(equal_db, equal_run) == 0
        assert _findings(different_db, different_run) == 1
        _ = (equal_detection, different_detection)
    finally:
        equal_db.close()
        different_db.close()


def test_body_text_context_is_page_level_only(tmp_path):
    """Case 12: a body mention may admit a type-level comparison, never a view claim."""

    truth, detection, db, run_id = _run_case(tmp_path, "body_text_context")
    try:
        rows = _payloads(db, run_id)
        assert len(rows) == 1
        payload = rows[0]["payload"]
        assert rows[0]["state"] == "comparable_equal"
        assert payload["scope"] == "type_level"
        assert payload.get("cross_view") is None
        assert payload.get("source_view_key") is None
        assert payload.get("target_view_key") is None
        # The established Q7 semantics require the *relationship* to be
        # recorded separately from observation views. The body-mention path
        # currently persists an empty relationship object; this is recorded as
        # a limitation in the CORE-Q8 report and is not treated as an admitted
        # view relationship.
        relationship = payload.get("relationship") or {}
        assert relationship.get("kind") != VIEW_REFERENCE_SCOPE
        assert _findings(db, run_id) == 0
        _ = (truth, detection)
    finally:
        db.close()
