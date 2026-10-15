"""Visual-to-element binding: non-vacuous end-to-end acceptance + negatives.

This suite exercises the *real* production path — the shipped response parser,
coordinate contract, validator, canonical materializer, the E-1 dimension adapter,
the visual-element binding verifier, the specialist planner and the
``dimension_consistency`` comparison — over the realistic synthetic geometry
fixture (:mod:`tests._v2_realistic_fixture`), whose values are connected to the
grid spans they measure by drawn grid lines, dimension lines, extension lines,
arrowheads and bounding grid-axis bubbles.

The positive case is non-vacuous: the planted ``GRID A-B`` raster-only discrepancy
is *only* reachable when the binding evidence (the located bounding labels) is
present. The negative controls each reach the same comparison path and are refused
or produce no finding for a specific, asserted reason. Ground truth is defined by
the fixture module, independently of runtime evidence.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bim_engine.skill_dimension import detect_default_unit, extract_native_dimensions
from tests._v2_binding_support import (
    AB_LABELS,
    AB_VALUE_PT,
    BC_LABELS,
    BC_VALUE_PT,
    run_two_passes,
)
from tests._v2_realistic_fixture import (
    CONTROL_BAND,
    PLANTED_CONFLICT,
    project_realistic_conflict,
)


def _findings(report):
    return [f.to_dict() for f in report.findings]


# ---------------------------------------------------------------------------
# Fixture authenticity / native-only unreadability
# ---------------------------------------------------------------------------


def test_raster_sheet_has_no_native_text_so_the_planted_value_is_unrecoverable(tmp_path):
    project = project_realistic_conflict(tmp_path)
    try:
        from tests._v2_realistic_fixture import raster_native_text

        assert raster_native_text(project) == ""
        default_unit = detect_default_unit(project.db, project.run_id)
        assert default_unit == "mm"
        raster = extract_native_dimensions(
            project.db, project.run_id, project.raster_page_uid, None,
            default_unit=default_unit,
        )
        assert raster == []  # native-only sees nothing on the scanned sheet
        native = extract_native_dimensions(
            project.db, project.run_id, project.native_page_uid, None,
            default_unit=default_unit,
        )
        spans = {(d.element_identifier, d.raw_value) for d in native}
        assert ("GRID A-B", "9400") in spans
        assert ("GRID B-C", "5000") in spans
        assert all(d.raw_value != "9700" for d in native)
    finally:
        project.db.close()


# ---------------------------------------------------------------------------
# Positive: the binding-supported discrepancy is detected as an AI candidate
# ---------------------------------------------------------------------------


def test_binding_supported_discrepancy_is_detected_as_ai_supported(tmp_path):
    project, reports = run_two_passes(tmp_path)
    try:
        findings = _findings(reports[-1])
        conflicts = [f for f in findings if f["element"] == PLANTED_CONFLICT["element"]]
        assert conflicts, "the planted raster-only discrepancy is detected via the binding"
        finding = conflicts[0]
        assert set(finding["values"]) == {
            PLANTED_CONFLICT["native_value"], PLANTED_CONFLICT["raster_value"]
        }
        assert finding["severity"] == "inquiry"
        assert finding["evidence_class"] == "interpreted"
        assert finding["skill_ids"] == ["dimension_consistency"]
        # Only the planted discrepancy is emitted (no false positives).
        assert len(findings) == 1
        # The result requires human verification and is not overstated as complete.
        assert reports[-1].engineering_complete is False
    finally:
        project.db.close()


def test_matching_control_band_reaches_the_comparison_and_is_not_flagged(tmp_path):
    """The control must genuinely reach the comparison stage (not be rejected)."""
    project, reports = run_two_passes(
        tmp_path, value=CONTROL_BAND["raster_value"],
        element=CONTROL_BAND["element"], value_pt=BC_VALUE_PT, labels=BC_LABELS,
    )
    try:
        assert _findings(reports[-1]) == []
        # Prove the control reading was admitted and comparable (non-vacuous): the
        # raster control dimension reached the canonical adapter's output.
        from bim_engine.drawing_model import build_collection_model
        from bim_engine.skill_dimension import localized_dimension_observations

        col = build_collection_model(project.db, project.run_id)
        drawing = col.drawing(project.raster_page_uid)
        admitted = localized_dimension_observations(
            drawing.observations, page_uid=project.raster_page_uid,
            source_identifier=(drawing.identity.full_identifier if drawing.identity else None),
            page_source_sha256=drawing.source_file_sha256,
            default_unit="mm",
        )
        assert any(
            d.element_identifier == "GRID B-C" and d.raw_value == "5000"
            for d in admitted
        ), "the control band must be admitted and comparable, not silently rejected"
    finally:
        project.db.close()


# ---------------------------------------------------------------------------
# Negative controls
# ---------------------------------------------------------------------------


def test_isolated_number_without_labels_cannot_manufacture_a_binding(tmp_path):
    project, reports = run_two_passes(tmp_path, report_labels=False)
    try:
        assert _findings(reports[-1]) == []
    finally:
        project.db.close()


def test_misbound_element_inconsistent_with_source_evidence_is_rejected(tmp_path):
    # The model claims GRID B-C for the GRID A-B value; only A/B labels are visible.
    project, reports = run_two_passes(tmp_path, element="GRID B-C")
    try:
        assert _findings(reports[-1]) == []
    finally:
        project.db.close()


def test_geometrically_inconsistent_bounding_labels_are_rejected(tmp_path):
    # The model claims GRID A-B but reports the "A" label on the *near* far side of
    # the value (still inside the crop), so the value is no longer bracketed by the
    # claimed span: the binding is refused by the bracket rule itself.
    project, reports = run_two_passes(
        tmp_path, wrong_label_coords=("A", (300.0, 99.0)),
    )
    try:
        assert _findings(reports[-1]) == []
        # Confirm the refusal is the bracket rule, not a discarded coordinate.
        diag = reports[-1].pipeline_diagnostics
        rejected = [
            r for r in diag["observations"] if r["reason"] == "binding_not_supported"
        ]
        assert rejected and "bracketed" in rejected[0]["binding"]["reason"]
    finally:
        project.db.close()


def test_unrelated_span_value_is_not_bound_to_the_planted_span(tmp_path):
    # The model reads the unrelated C-D "3000" but binds it to GRID A-B: refused.
    project, reports = run_two_passes(
        tmp_path, value="3000", element="GRID A-B",
        value_pt=(776.0, 200.0), labels=AB_LABELS,
    )
    try:
        assert _findings(reports[-1]) == []
    finally:
        project.db.close()


# ---------------------------------------------------------------------------
# Independent TP/FP/FN measurement over the prepared cases
# ---------------------------------------------------------------------------


def _measure(tmp_path: Path, **kwargs):
    project, reports = run_two_passes(tmp_path, **kwargs)
    try:
        return _findings(reports[-1])
    finally:
        project.db.close()


def test_tp_fp_fn_over_the_prepared_cases(tmp_path):
    # Positive: the planted discrepancy must be detected (a true positive).
    pos = _measure(tmp_path / "pos")
    tp = sum(
        1 for f in pos
        if f["element"] == "GRID A-B"
        and set(f["values"]) == {"9400", "9700"}
    )
    fp = len(pos) - tp
    assert tp == 1 and fp == 0

    # Controls/negatives: no finding may be produced (no false positives), and the
    # positive case must have fired (no false negative).
    negatives = [
        _measure(tmp_path / f"neg{i}", **kw)
        for i, kw in enumerate([
            {"report_labels": False},
            {"element": "GRID B-C"},
            {"wrong_label_coords": ("A", (500.0, 99.0))},
            {"value": "3000", "element": "GRID A-B", "value_pt": (776.0, 200.0),
             "labels": AB_LABELS},
            {"value": "5000", "element": "GRID B-C", "value_pt": BC_VALUE_PT,
             "labels": BC_LABELS},
        ])
    ]
    assert all(fs == [] for fs in negatives)
    assert tp == 1  # the true positive fired (no false negative)


# ---------------------------------------------------------------------------
# Binding verification unit semantics (pure)
# ---------------------------------------------------------------------------


def test_pipeline_diagnostics_distinguish_binding_from_reading(tmp_path):
    # Positive: the value is read AND element-bound AND comparison-ready.
    project, reports = run_two_passes(tmp_path / "pos")
    try:
        diag = reports[-1].pipeline_diagnostics
        counts = diag["counts"]
        assert counts["model_observation_received"] >= 1
        assert counts["comparison_ready_admitted"] == 1
        assert counts["element_binding_established"] == 1
        assert counts["engineering_finding_generated"] == 1
        assert counts["human_verification_required"] == 1
        # The binding proof names the located labels it used.
        binding_records = [
            r for r in diag["observations"] if r.get("binding")
        ]
        assert binding_records and any(
            r["binding"]["bound"] for r in binding_records
        )
    finally:
        project.db.close()


def test_pipeline_diagnostics_record_binding_rejection_reason(tmp_path):
    # Negative: the model returned a readable value but no located labels, so the
    # value was NOT bound — the diagnostics must say so, with a reason.
    project, reports = run_two_passes(tmp_path / "neg", report_labels=False)
    try:
        diag = reports[-1].pipeline_diagnostics
        counts = diag["counts"]
        assert counts["comparison_ready_admitted"] == 0
        assert counts["binding_rejected"] >= 1
        rejected = [
            r for r in diag["observations"]
            if r["reason"] == "binding_not_supported"
        ]
        assert rejected and rejected[0]["binding"]["bound"] is False
        assert rejected[0]["binding"]["reason"]
    finally:
        project.db.close()


_DETERMINISM = """
import hashlib, tempfile
from pathlib import Path
from tests._v2_realistic_fixture import realistic_dimension_pdf, project_realistic_conflict
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    p = root / "sheet.pdf"
    realistic_dimension_pdf(p, number="90071-AR-902-60000-1-00-A41",
                            ab="9400", bc="5000", deterministic=True)
    print(hashlib.sha256(p.read_bytes()).hexdigest())
    c = project_realistic_conflict(root / "coll")
    try:
        print(c.db.conn.execute(
            "SELECT group_concat(sha256, ',') FROM (SELECT sha256 FROM run_files "
            "WHERE run_id=? ORDER BY rel_path)", (c.run_id,)).fetchone()[0])
    finally:
        c.db.close()
"""


def test_realistic_fixture_is_byte_reproducible_across_processes():
    import subprocess
    import sys

    engine = Path(__file__).resolve().parents[1]
    runs = [
        subprocess.run(
            [sys.executable, "-c", _DETERMINISM], cwd=str(engine),
            capture_output=True, text=True,
        )
        for _ in range(2)
    ]
    assert all(r.returncode == 0 for r in runs), [r.stderr for r in runs]
    assert runs[0].stdout == runs[1].stdout
    assert runs[0].stdout.strip()


def test_binding_manifest_is_current_proposed_and_unauthorized():
    from tools.v2_binding_manifest import MANIFEST_PATH, main

    assert main(["--check"]) == 0
    import json as _json

    manifest = _json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["status"] == "PROPOSED"
    assert "NONE" in manifest["authorization"]
    assert manifest["workload"]["max_external_requests"] >= (
        manifest["workload"]["declared_content_identities"]
    )
    assert manifest["cumulative_external_attempt_accounting"]["this_manifest_attempts"] == 0


def test_binding_verifier_refuses_and_explains():
    from bim_engine.constants import DIM_DIRECTION_HORIZONTAL
    from bim_engine.v2_element_binding import ContextLabel, verify_span_binding

    labels = (
        ContextLabel("A", 176.0, 99.0, ("sha", "x")),
        ContextLabel("B", 416.0, 99.0, ("sha", "x")),
    )
    bound = verify_span_binding(296.0, 200.0, "GRID A-B", labels)
    assert bound.bound and bound.element == "GRID A-B"
    assert bound.direction == DIM_DIRECTION_HORIZONTAL
    # Not bracketed: refused with a reason.
    refused = verify_span_binding(500.0, 200.0, "GRID A-B", labels)
    assert refused.bound is False and refused.reason
    # No located labels: an isolated number can never manufacture a binding.
    empty = verify_span_binding(296.0, 200.0, "GRID A-B", ())
    assert empty.bound is False


def test_binding_verifier_handles_vertical_digit_spans():
    from bim_engine.constants import DIM_DIRECTION_VERTICAL
    from bim_engine.v2_element_binding import ContextLabel, verify_span_binding

    # A vertical span (digits) is bracketed on y; labels share a column.
    labels = (
        ContextLabel("1", 58.0, 165.0, ("sha", "x")),
        ContextLabel("2", 58.0, 365.0, ("sha", "x")),
    )
    bound = verify_span_binding(180.0, 265.0, "GRID 1-2", labels)
    assert bound.bound and bound.direction == DIM_DIRECTION_VERTICAL
    # Same span but the labels are not on one column: refused.
    skew = (
        ContextLabel("1", 58.0, 165.0, ("sha", "x")),
        ContextLabel("2", 200.0, 365.0, ("sha", "x")),
    )
    assert verify_span_binding(180.0, 265.0, "GRID 1-2", skew).bound is False
    # Value not bracketed on y: refused.
    assert verify_span_binding(180.0, 500.0, "GRID 1-2", labels).bound is False


def test_binding_rule_supports_wide_spans_but_the_crop_bounds_them():
    from bim_engine.v2_element_binding import ContextLabel, verify_span_binding
    from bim_engine.v2_localized_inspection import DIMENSION_CONTEXT_PT

    # The geometric rule is crop-independent: a ~400 pt span (≈7.2 m at 1:50) binds
    # when both bounding labels are located, regardless of the crop constant.
    wide = (
        ContextLabel("A", 200.0, 99.0, ("sha", "x")),
        ContextLabel("B", 600.0, 99.0, ("sha", "x")),
    )
    assert verify_span_binding(400.0, 200.0, "GRID A-B", wide).bound is True
    # The crop is the bound: the fixture's 240 pt span fits inside one crop.
    assert 2 * DIMENSION_CONTEXT_PT >= 240.0
    # A span whose far endpoint is not located cannot be bound from one crop (the
    # documented limitation): it stays an unresolved observation, never a guess.
    assert verify_span_binding(400.0, 200.0, "GRID A-B", (
        ContextLabel("A", 200.0, 99.0, ("sha", "x")),
    )).bound is False


def test_binding_verifier_rejects_non_finite_label_coordinates():
    from bim_engine.v2_element_binding import ContextLabel, verify_span_binding

    nan_labels = (
        ContextLabel("A", 176.0, float("nan"), ("sha", "x")),
        ContextLabel("B", 416.0, 99.0, ("sha", "x")),
    )
    # NaN must never silently skip the band check.
    assert verify_span_binding(296.0, 200.0, "GRID A-B", nan_labels).bound is False
    inf_labels = (
        ContextLabel("A", 176.0, 99.0, ("sha", "x")),
        ContextLabel("B", float("inf"), 99.0, ("sha", "x")),
    )
    assert verify_span_binding(296.0, 200.0, "GRID A-B", inf_labels).bound is False


def test_diagnostics_do_not_count_stages_never_reached():
    from bim_engine.v2_element_binding import ContextLabel
    from bim_engine.v2_pipeline_diagnostics import pipeline_diagnostics

    class _Obs:
        observation_type = "dimension"
        validation_status = "short_label_localized_supported"
        evidence_level = None
        text_seen = "9700"
        element_identifier = None
        unit = "mm"
        pdf_x = None
        pdf_y = None
        acquisition = {
            "render_kind": "region", "source_content_fingerprint": "b" * 64,
            "region_key": "r", "image_sha256": "sha-x",
            "crop_x0": 0.0, "crop_y0": 0.0, "crop_x1": 10.0, "crop_y1": 10.0,
        }

    class _Drawing:
        page_uid = "p"
        identity = None
        source_file_sha256 = "b" * 64
        observations = (_Obs(),)

    class _Col:
        drawings = (_Drawing(),)

    diag = pipeline_diagnostics(_Col(), (), default_unit="mm")
    counts = diag["counts"]
    # No source coordinate: coordinate validation did NOT pass, value/unit were not
    # reached.
    assert counts["model_observation_received"] == 1
    assert counts["coordinate_validation_passed"] == 0
    assert counts["source_localization_passed"] == 1
    assert counts["dimension_value_parsed"] == 0
    assert counts["unit_established"] == 0
    assert counts["comparison_ready_admitted"] == 0
    assert diag["dimension_observations"] == 1


def test_binding_verifier_is_deterministic_regardless_of_label_order():
    from bim_engine.v2_element_binding import ContextLabel, verify_span_binding

    labels = (
        ContextLabel("B", 416.0, 99.0, ("sha", "x")),
        ContextLabel("A", 176.0, 99.0, ("sha", "x")),
    )
    forward = verify_span_binding(296.0, 200.0, "A-B", labels)
    backward = verify_span_binding(
        296.0, 200.0, "A-B", tuple(reversed(labels))
    )
    assert forward.to_dict() == backward.to_dict()
    assert forward.bound


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
