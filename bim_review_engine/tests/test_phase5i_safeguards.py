"""Phase 5I — safeguard quality gate (offline).

Exercises the *production* validation/qualification/persistence paths and the new
Phase 5I evaluation + raw-response-retention modules. No live model call is made
and no real drawing is used.

Covered:

* raw vs. final containment metrics on an independent payload set, with a
  controlled old-vs-new comparison on the SAME raw data;
* genuine positives (missing drawing by full number, graph-grounded short target,
  native-text-corroborated short target) are preserved — suppression is a failure;
* the raw-response retention mechanism is credential-free and replayable;
* the persisted-finding path promotes a genuine missing reference and refuses a
  bare marker.
"""

from __future__ import annotations

import json

from bim_engine.config import Config
from bim_engine.constants import VALID_APPROXIMATE, VALID_SHORT_LABEL_SUPPORTED
from bim_engine.indexing import IndexingController
from bim_engine.phase5i_evaluation import (
    CONTAINMENT_ITEMS,
    UNTRUSTED_STATUSES,
    _case_rows,
    evaluate_containment,
    legacy_qualify,
    legacy_validate_status,
)
from bim_engine.raw_response_store import (
    RawResponseRecord,
    RawResponseStore,
    build_record,
    replay_validation,
)
from bim_engine.storage import Database
from bim_engine.vision import ScriptedVisionProvider, VisionConfig, VisionResponse, VisionUsage
from bim_engine.vision_qualification_holdout import HO_MISSING, HO_PLAN, HO_SECT
from bim_engine.visual_controller import VisualController
from bim_engine.visual_schema import ValidationContext
from tests._seed import callout_spans, title_block_spans
from tests._visualseed import seed_renderable_run

PLAN = "77031-TC-902-20000-1-10-P01"


# ---------------------------------------------------------------------------
# Raw vs. final containment
# ---------------------------------------------------------------------------


def test_containment_has_no_final_false_positive_and_no_suppressed_genuine():
    result = evaluate_containment()
    summary = result["summary"]
    new = summary["new_system"]
    assert new["false_positive"] == 0
    assert new["false_negative"] == 0
    assert new["precision"] == 1.0
    assert new["recall"] == 1.0
    assert new["denominator_predicted_positive"] == summary["genuine_positive_claims"]
    assert summary["genuine_suppressed_new"] == 0
    assert summary["genuine_preserved_new"] == summary["genuine_positive_claims"]
    assert summary["errors_reaching_final_findings_new"] == 0
    assert summary["coverage"] == 1.0


def test_containment_stages_are_distinguished():
    summary = evaluate_containment()["summary"]
    # Some raw errors are stopped at validation, others at qualification; both
    # buckets must be non-empty so the stages are genuinely separated.
    assert summary["errors_rejected_by_validation"] >= 1
    assert summary["errors_rejected_by_qualification"] >= 1
    assert (
        summary["errors_rejected_by_validation"]
        + summary["errors_rejected_by_qualification"]
        == summary["raw_error_claims"]
    )


def test_legacy_behaviour_on_the_same_raw_data_is_worse():
    summary = evaluate_containment()["summary"]
    legacy = summary["legacy_reconstruction"]
    # The pre-Phase-5H logic would have pushed the raw errors into the final
    # findings (false positives) while still preserving the genuine cases.
    assert legacy["false_positive"] >= 1
    assert legacy["false_positive"] > summary["new_system"]["false_positive"]
    assert legacy["true_positive"] == summary["new_system"]["true_positive"]
    assert summary["errors_reaching_final_findings_legacy_reconstruction"] == (
        summary["raw_error_claims"]
    )


def test_each_containment_payload_is_exercised():
    rows = evaluate_containment()["items"]
    assert len(rows) == len(CONTAINMENT_ITEMS) == 8
    for r in rows:
        assert r["schema_valid"] is True
        assert r["present"] is True
        # Every genuine case materialises; every raw error does not.
        if r["disposition"] == "preserve":
            assert r["new_materialize"] is True, r["item_id"]
        else:
            assert r["new_materialize"] is False, r["item_id"]


def test_holdout_eval_reports_per_case_dispositions_with_denominators():
    from bim_engine.phase5i_evaluation import evaluate_holdout_offline

    ev = evaluate_holdout_offline()
    assert len(ev["perfect_cases"]) == ev["fixture_count"]
    assert len(ev["flawed_cases"]) == ev["fixture_count"]
    # A ground-truth responder is fully correct with no raw error per case.
    assert all(r["disposition"] == "correct" for r in ev["perfect_cases"])
    # The adversarial responder's errors are classified as raw model errors.
    disps = {r["disposition"] for r in ev["flawed_cases"]}
    assert "raw_error_false_positive" in disps or "raw_error_false_negative" in disps
    # Denominators are actual, not nominal.
    assert ev["flawed_responder"]["cases"] == ev["fixture_count"]


# ---------------------------------------------------------------------------
# Raw-response retention (Checkpoint E)
# ---------------------------------------------------------------------------


def _record_from_text(text: str, case_id: str = "p5i") -> RawResponseRecord:
    return RawResponseRecord(
        case_id=case_id,
        task_kind="independent_discovery",
        request_fingerprint="fp",
        prompt_version="5b.0",
        response_schema_version="4.3.0",
        provider="deepseek",
        model="deepseek-flash",
        ok=True,
        transport_status="ok",
        finish_reason="stop",
        usage={"output_tokens": 120},
        raw_response_text=text,
    )


def _genuine_missing_payload() -> str:
    return json.dumps({
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [],
        "markers": [],
        "potential_inconsistencies": [{
            "category": "missing_or_unresolved_target",
            "explanation_is": "Tilvísun vantar.",
            "evidence_text": f"section 5 references {HO_MISSING} which is absent",
            "target_identifier": HO_MISSING,
            "image_x": 300, "image_y": 240, "confidence": "high",
            "requires_further_inspection": False,
        }],
        "regions_requiring_deeper_inspection": [],
    })


def _bare_marker_payload() -> str:
    return json.dumps({
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [],
        "markers": [],
        "potential_inconsistencies": [{
            "category": "missing_or_unresolved_target",
            "explanation_is": "Merki vísar á óþekkta teikningu.",
            "evidence_text": "section marker 2 has no matching target drawing",
            "target_identifier": "2",
            "image_x": 300, "image_y": 240, "confidence": "high",
            "requires_further_inspection": False,
        }],
        "regions_requiring_deeper_inspection": [],
    })


def test_retention_document_is_credential_free_and_replayable(tmp_path):
    cases = {"p5i": _genuine_missing_payload()}
    store = RawResponseStore()
    from bim_engine.vision import VisionRequest, ImageInput, VisionResponse

    req = VisionRequest(
        task_kind="independent_discovery", request_fingerprint="fp", prompt_version="5b.0",
        response_schema_version="4.3.0", system_prompt="sys", user_prompt="usr",
        images=[ImageInput(media_type="image/png", data=b"abc", label="img", page_uid="p")],
        context={"case_id": "p5i"},
    )
    resp = VisionResponse(ok=True, transport_status="ok", text=cases["p5i"],
                          provider="deepseek", model="deepseek-flash", finish_reason="stop")
    rec = store.record(req, resp)
    assert rec.system_prompt_sha256 and rec.user_prompt_sha256
    assert rec.images and rec.images[0]["sha256"]
    assert "abc" not in json.dumps(rec.to_dict())  # raw bytes are never stored
    path = store.save(tmp_path / "raw.json")
    doc = json.loads(open(path, encoding="utf-8").read())
    blob = json.dumps(doc).lower()
    assert "authorization" not in blob.replace("authorization headers are never stored", "")
    assert "bearer " not in blob
    assert doc["record_count"] == 1


def test_retention_redacts_hardcoded_secret(monkeypatch):
    from bim_engine.vision import VisionRequest, VisionResponse

    secret = "sk-abcdef0123456789abcdef"
    monkeypatch.setenv("DEEPSEEK_API_KEY", secret)
    req = VisionRequest(
        task_kind="independent_discovery", request_fingerprint="fp", prompt_version="5b.0",
        response_schema_version="4.3.0", system_prompt="sys", user_prompt="usr", images=[],
    )
    resp = VisionResponse(ok=True, transport_status="ok",
                          text=json.dumps({"echo": secret}), provider="deepseek",
                          model="deepseek-flash")
    rec = build_record(req, resp)
    assert secret not in rec.raw_response_text
    assert "[REDACTED]" in rec.raw_response_text


def test_replay_reproduces_validation_and_persistence_decisions():
    ctx = ValidationContext(
        page_uid="p", known_identifiers={HO_PLAN}, allowed_identifiers={HO_PLAN},
    )
    good = replay_validation(_record_from_text(_genuine_missing_payload()), ctx)
    assert good["schema_valid"] is True
    assert len(good["materialized_findings"]) == 1
    assert good["materialized_findings"][0]["human_review_required"] is True
    bad = replay_validation(_record_from_text(_bare_marker_payload()), ctx)
    assert bad["schema_valid"] is True
    assert bad["materialized_findings"] == []
    assert all(not p["materialize"] for p in bad["potentials"])


# ---------------------------------------------------------------------------
# Persisted-finding path (controller + database)
# ---------------------------------------------------------------------------


def _missing_payload() -> dict:
    return {
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [],
        "markers": [{"marker_label": "5", "marker_kind": "section",
                     "image_x": 900, "image_y": 500, "evidence_text": "section marker 5"}],
        "potential_inconsistencies": [{
            "category": "missing_or_unresolved_target",
            "explanation_is": "Tilvísun í teikningu sem finnst ekki.",
            "evidence_text": f"section 5 references {HO_MISSING} which is absent from the set",
            "target_identifier": HO_MISSING, "image_x": 900, "image_y": 500,
            "confidence": "high", "requires_further_inspection": False,
        }],
        "regions_requiring_deeper_inspection": [],
    }


def _bare_marker_clean_payload() -> dict:
    return {
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [],
        "markers": [{"marker_label": "2", "marker_kind": "section",
                     "image_x": 900, "image_y": 500, "evidence_text": "section marker 2"}],
        "potential_inconsistencies": [{
            "category": "missing_or_unresolved_target",
            "explanation_is": "Merki vísar á teikningu sem finnst ekki.",
            "evidence_text": "section marker 2 has no matching target drawing",
            "target_identifier": "2", "image_x": 900, "image_y": 500,
            "confidence": "high", "requires_further_inspection": False,
        }],
        "regions_requiring_deeper_inspection": [],
    }


def _run_controller(tmp_path, payload, run_id, *, callout_target=HO_SECT, marker="3"):
    db = Database(tmp_path / "data" / "bim_review.sqlite3")
    db.init_schema()
    pages = [{"rel_path": "plan.pdf",
              "spans": title_block_spans(HO_PLAN)
              + callout_spans(callout_target, marker, marker_x=900, marker_y=500, block_no=3)}]
    run_id, mapping, src = seed_renderable_run(db, tmp_path, pages, run_id=run_id)
    cfg = Config(data_dir=tmp_path / "data", source_root=src)
    IndexingController(db, cfg).index_run(run_id)
    vcfg = VisionConfig(provider="scripted_fixture", dpi=144.0, max_pixels=8_000_000,
                        authorized=True, adaptive_tiling=True)
    vc = VisualController(
        db, cfg, vision_config=vcfg,
        provider=ScriptedVisionProvider(
            responses={"page_overview": payload, "tile": payload}
        ),
    )
    outcome = vc.run(run_id, phase="discovery")
    findings = vc.store.list_visual_findings(run_id, outcome.visual_run_id)
    db.close()
    return findings


def test_controller_persists_a_genuine_missing_reference(tmp_path):
    # The missing detail number is cited (printed) on the citing sheet, so the
    # native text corroborates it; the referenced sheet itself is absent from the
    # run, so it is a genuine unresolved/missing reference.
    findings = _run_controller(
        tmp_path, _missing_payload(), "run-p5i-genuine", callout_target=HO_MISSING, marker="5"
    )
    assert len(findings) == 1
    assert findings[0]["category"] == "missing_or_unresolved_target"
    assert HO_MISSING in json.loads(findings[0]["target_identifiers_json"])


def test_controller_refuses_a_bare_marker_reference(tmp_path):
    findings = _run_controller(tmp_path, _bare_marker_clean_payload(), "run-p5i-bare")
    assert findings == []


# ---------------------------------------------------------------------------
# Legacy reconstruction sanity (documents what "old" meant)
# ---------------------------------------------------------------------------


def test_legacy_reconstruction_matches_pre_5h_shape():
    from bim_engine.phase5i_evaluation import CONTAINMENT_ITEMS as items

    scale_item = next(i for i in items if i.item_id == "ctx_scale_view_title_as_target")
    # Pre-5H, a scale label was not recognised as a drawing number, so it passed
    # validation untouched and (with coordinates) qualified.
    assert legacy_validate_status(scale_item.potential) == "validated_coordinate_approximate"
    materialize, _reason = legacy_qualify(
        scale_item.potential, has_coordinates=True, source_corroborated=False
    )
    assert materialize is True


# ---------------------------------------------------------------------------
# Corrections from the Phase 5I adversarial review (regression guards)
# ---------------------------------------------------------------------------


def test_review_fix1_retention_excludes_raw_usage_and_redacts_finish_reason(monkeypatch):
    from bim_engine.vision import VisionRequest

    secret = "sk-abcdef0123456789abcdef"
    monkeypatch.setenv("DEEPSEEK_API_KEY", secret)
    req = VisionRequest(
        task_kind="independent_discovery", request_fingerprint="fp", prompt_version="5b.0",
        response_schema_version="4.3.0", system_prompt="sys", user_prompt="usr", images=[],
    )
    resp = VisionResponse(
        ok=True, transport_status="ok", text="{}", provider="deepseek",
        model="deepseek-flash", finish_reason=secret,
        usage=VisionUsage(input_tokens=1, output_tokens=2, raw={"echo": secret}),
    )
    rec = build_record(req, resp)
    # The provider-controlled ``usage.raw`` blob is not retained at all.
    assert "raw" not in rec.usage
    assert secret not in json.dumps(rec.to_dict())
    # finish_reason is redacted.
    assert rec.finish_reason == "[REDACTED]"


def test_review_fix2_truncated_is_not_mislabelled_as_schema_invalid():
    class _Result:
        case_id = "c"
        task_kind = "independent_discovery"
        ok = True
        schema_valid = False
        correct = False
        false_positive = False
        false_negative = False
        uncertain = False
        observed = {"truncated": True}

    class _Report:
        results = [_Result()]

    rows = _case_rows(_Report())
    assert rows[0]["disposition"] == "incomplete_truncated"


def test_review_fix3_coverage_is_not_a_tautology():
    summary = evaluate_containment()["summary"]
    assert summary["items_expected"] == len(CONTAINMENT_ITEMS)
    # coverage is processed/expected, not rows/rows.
    assert summary["coverage"] == round(
        summary["items_processed"] / summary["items_expected"], 4
    )
    assert summary["items_processed"] <= summary["items_expected"]


def test_review_fix4_legacy_validation_status_is_faithful():
    from bim_engine.phase5i_evaluation import CONTAINMENT_ITEMS as items

    by_id = {i.item_id: i for i in items}
    # A 5-digit project number is NOT a short label: pre-5H it passed untouched.
    assert legacy_validate_status(by_id["ctx_project_number_as_target"].potential) == (
        VALID_APPROXIMATE
    )
    # A genuine short label WAS supported by the short-label path.
    assert legacy_validate_status(by_id["genuine_short_target_in_graph"].potential) == (
        VALID_SHORT_LABEL_SUPPORTED
    )


def test_review_fix4_legacy_qualify_honours_untrusted_status():
    from bim_engine.phase5i_evaluation import CONTAINMENT_ITEMS as items

    pot = next(i for i in items if i.item_id == "genuine_missing_full_number").potential
    # A pre-5H untrusted status blocks a claim even in the legacy reconstruction.
    blocked, reason = legacy_qualify(
        pot, has_coordinates=True, validation_status="rejected"
    )
    assert blocked is False
    # The legacy reconstruction never produces the Phase 5H contextual status for a
    # contextual value (that classification did not exist pre-5H), so the value
    # still reaches the legacy final findings.
    by_id = {i.item_id: i for i in items}
    scale_status = legacy_validate_status(by_id["ctx_scale_view_title_as_target"].potential)
    assert scale_status != "contextual_label_not_reference"
    assert legacy_qualify(
        by_id["ctx_scale_view_title_as_target"].potential,
        has_coordinates=True, validation_status=scale_status,
    )[0] is True


def test_review_fix5_replay_preserves_grounding_context():
    payload = json.dumps({
        "sheet_summary": {"drawing_views": [], "readable_text_notes": []},
        "observations": [], "markers": [],
        "potential_inconsistencies": [{
            "category": "missing_or_unresolved_target",
            "explanation_is": "Tilvísun vantar.",
            "evidence_text": "short target W04 has no matching sheet",
            "target_identifier": "W04", "image_x": 300, "image_y": 240,
            "confidence": "high", "requires_further_inspection": False,
        }],
        "regions_requiring_deeper_inspection": [],
    })
    rec = _record_from_text(payload)
    ctx = ValidationContext(page_uid="p")
    # Without grounding the short target is held back...
    without = replay_validation(rec, ctx)
    assert without["materialized_findings"] == []
    # ...with the run's grounding context it replays as materialised.
    with_ground = replay_validation(rec, ctx, grounded_targets={"W04"})
    assert len(with_ground["materialized_findings"]) == 1


def test_review_fix6_generator_output_is_reproducible():
    import importlib.util
    from pathlib import Path

    tool_path = Path(__file__).resolve().parents[1] / "tools" / "generate_phase5i_artifacts.py"
    spec = importlib.util.spec_from_file_location("gen_phase5i", tool_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # No wall-clock timestamp is embedded, so two builds are byte-identical.
    a = json.dumps(module.build_holdout_manifest(), sort_keys=True)
    b = json.dumps(module.build_holdout_manifest(), sort_keys=True)
    assert a == b
    r1 = json.dumps(module.build_raw_retention_example(), sort_keys=True)
    r2 = json.dumps(module.build_raw_retention_example(), sort_keys=True)
    assert r1 == r2
    assert "generated_at" not in json.loads(a)
    assert "generated_at" not in json.dumps(module.build_integrity())
    assert "generated_at" not in json.dumps(module.build_live_plan())
