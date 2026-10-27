"""CORE 3A — resolve the accepted Core 2R-F V1/V2 materialization ambiguity.

The baseline could not distinguish whether V2:

1. generated and correctly suppressed the same claims as duplicates;
2. updated existing comparison/evidence records;
3. did not execute the expected comparison; or
4. produced an unresolved question instead of a finding.

This test uses the existing production Core 2 bridge fixture and reads the
durable V2 requirement/question/comparison records. It does not change any
deduplication or evidence-validation semantics.
"""

from __future__ import annotations

import json

from bim_engine.storage import Database

from tests.test_offline_core2_full_review import _pipeline, _tagged_pair


def _payloads(db: Database, run_id: str):
    rows = db.conn.execute(
        "SELECT requirement_id, skill_id, result_json "
        "FROM v2_requirement_results WHERE run_id = ? ORDER BY requirement_id",
        (run_id,),
    ).fetchall()
    for row in rows:
        item = dict(row)
        try:
            item["payload"] = json.loads(item["result_json"] or "{}")
        except Exception:
            item["payload"] = {}
        yield item


def test_v2_dimension_claim_is_an_open_question_not_a_duplicate_finding(tmp_path):
    db, cfg, run_id, mapping, dispatcher, outcome, detection = _tagged_pair(tmp_path)
    db.close()
    _pipeline(
        cfg.data_dir,
        run_id,
        "visual",
        "--analysis-mode",
        "v2_engineering",
        "--phase",
        "full",
        "--v2-localized-escalation",
    )
    db = Database(cfg.db_path)
    try:
        # The operator-facing finding rows remain the two V1 native findings.
        findings = [
            dict(row)
            for row in db.conn.execute(
                "SELECT fingerprint, comparison_json FROM visual_findings "
                "WHERE run_id = ?",
                (run_id,),
            )
        ]
        assert len(findings) == 2
        for finding in findings:
            comparison = json.loads(finding["comparison_json"] or "{}")
            assert comparison["pipeline"] == "v1_native"
            assert comparison["projection_producer"] == "v1_native"
            assert comparison["scope"] == "type_level"
            assert set(comparison.get("provenance_variants") or {}) == {
                "v1_native",
                "v2_deterministic",
            }

        payloads = list(_payloads(db, run_id))

        # (3) V2 did execute the expected dimension comparison.
        dimension_results = [
            item
            for item in payloads
            if item["skill_id"] == "dimension_consistency"
            and int((item["payload"] or {}).get("candidate_count") or 0) >= 2
        ]
        assert dimension_results, "V2 dimension_consistency did not run"
        contradictions = dimension_results[0]["payload"]["contradictions"]
        assert {item["element_identifier"] for item in contradictions} == {
            "COLUMN TYPE S2"
        }
        assert {item["property_name"] for item in contradictions} == {
            "cross_section_width",
            "cross_section_depth",
        }

        # (2) V2 persisted comparison records for the same claims.
        v2_comparisons = db.conn.execute(
            "SELECT COUNT(*) n FROM visual_comparisons "
            "WHERE run_id = ? AND comparison_kind = 'v2_dimension_consistency'",
            (run_id,),
        ).fetchone()["n"]
        assert v2_comparisons >= 2

        # (4) V2's own evidence validation refused to materialize the claim and
        # asked for independent native evidence. Its own restatement is not
        # treated as independent corroboration; this is the existing policy.
        assessments = [
            item
            for item in payloads
            if item["skill_id"] == "evidence_finding_validation"
            and int(
                ((item["payload"] or {}).get("result") or {}).get("detail", {}).get(
                    "assessed"
                )
                or 0
            )
            >= 2
        ]
        assert assessments, "V2 evidence validation did not assess the claims"
        result = assessments[0]["payload"]["result"]
        assert int(result["detail"]["admitted"]) == 0
        assert len(result["observations"]) == 2
        for observation in result["observations"]:
            assert observation["classification"] == "unsupported_claim"
            assert observation["materialize"] is False
            assert observation["requirements"]["independent_native_corroboration"] is False
            assert any(
                "restating itself" in reason for reason in observation["reasons"]
            )

        questions = [
            dict(row)
            for row in db.conn.execute(
                "SELECT origin, status, subject_key, statement, payload_json "
                "FROM v2_questions WHERE run_id = ?",
                (run_id,),
            )
        ]
        native_questions = [
            item
            for item in questions
            if item["origin"] == "additional_evidence_required"
            and item["subject_key"] == "COLUMN TYPE S2"
            and item["status"] == "open"
        ]
        assert len(native_questions) == 2
        assert all(
            "independent native evidence" in item["statement"]
            for item in native_questions
        )

        # (1) No duplicate materialization occurred. The same logical claim has
        # exactly one operator-facing row per property, and its canonical
        # projection remains the V1 native one. V2 attached its own producer
        # variant to that same row; it did not create a second finding.
        fingerprints = [row["fingerprint"] for row in findings]
        assert len(set(fingerprints)) == 2
        finding_count = db.conn.execute(
            "SELECT COUNT(*) n FROM visual_findings WHERE run_id = ?",
            (run_id,),
        ).fetchone()["n"]
        assert finding_count == 2
    finally:
        db.close()
