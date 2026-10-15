"""Corrective action §6 — model-dependent discrepancy ground truth.

Proves:

* native-only processing cannot detect the planted raster conflict (a genuine
  false negative for the deterministic native path, by design);
* a correctly validated *localized* reading supplies the missing side and the
  existing deterministic comparison then reports the discrepancy — while the
  matching control band and the nearby unrelated grid labels are never confused.

The localized reading is built exactly as the model-localized dimension contract
requires (declared element trusted only as metadata; value parsed deterministically;
basis marks it non-native so it can never override native geometry). It is a
*candidate* discrepancy: this test asserts the comparison layer, not an
independently verified engineering fact.
"""

from __future__ import annotations

import hashlib
import json

from bim_engine.skill_dimension import DimensionObservation, compare_dimension_pairs
from tests._v2_corrective_fixture import (
    CONTROL_BAND,
    PLANTED_CONFLICT,
    analyze,
    conflict_elements,
    localized_dimension,
    native_dimensions,
    project_model_dependent_conflict,
)


def test_native_only_cannot_detect_the_planted_raster_conflict(tmp_path):
    project = project_model_dependent_conflict(tmp_path)
    native = native_dimensions(project)
    assert not [
        d for d in native if d.page_uid == project.raster_page_uid
    ], "the scanned sheet has no native text layer"
    analysis = analyze(project, [])
    assert PLANTED_CONFLICT["element"] not in conflict_elements(analysis)
    assert not analysis.conflicts


def test_validated_localized_evidence_supports_the_discrepancy_check(tmp_path):
    project = project_model_dependent_conflict(tmp_path)
    reading = localized_dimension(
        project, raw_value="9700", element="GRID A-B", pdf_x=282.0, pdf_y=697.0
    )
    analysis = analyze(project, [reading])
    assert PLANTED_CONFLICT["element"] in conflict_elements(analysis)
    conflict = next(
        c for c in analysis.conflicts if c.element_identifier == "GRID A-B"
    )
    values = {round(conflict.source.value, 3), round(conflict.target.value, 3)}
    assert values == {9400.0, 9700.0}
    assert conflict.target.basis == "model_localized_crop" or (
        conflict.source.basis == "model_localized_crop"
    )


def test_control_band_does_not_fire(tmp_path):
    project = project_model_dependent_conflict(tmp_path)
    reading = localized_dimension(
        project, raw_value="5000", element="GRID B-C", pdf_x=522.0, pdf_y=697.0
    )
    analysis = analyze(project, [reading])
    assert CONTROL_BAND["element"] not in conflict_elements(analysis)
    assert any(
        {a.element_identifier, b.element_identifier} == {CONTROL_BAND["element"]}
        for a, b in analysis.equal_pairs
    )


def test_nearby_unrelated_labels_are_not_confused(tmp_path):
    project = project_model_dependent_conflict(tmp_path)
    mis_bound = localized_dimension(
        project, raw_value="9700", element="GRID C-D", pdf_x=700.0, pdf_y=697.0
    )
    analysis = analyze(project, [mis_bound])
    assert "GRID A-B" not in conflict_elements(analysis)
    marker = DimensionObservation(
        page_uid=project.raster_page_uid, source_identifier=None,
        raw_value="1", value=1.0, unit="", family="unitless", direction="horizontal",
        element_identifier=None, property_name="measurement",
        pdf_x=58.0, pdf_y=165.0, evidence_text="grid digit 1",
    )
    assert not marker.comparable()
    assert not compare_dimension_pairs(
        [marker], connected_pairs=project.related_pairs
    ).conflicts


def test_fixture_is_reproducible_and_content_bound(tmp_path):
    first = project_model_dependent_conflict(tmp_path / "a")
    second = project_model_dependent_conflict(tmp_path / "b")

    def hashes(project):
        rows = project.db.conn.execute(
            "SELECT rf.rel_path, rf.sha256 FROM run_files rf "
            "WHERE rf.run_id = ? ORDER BY rf.rel_path",
            (project.run_id,),
        ).fetchall()
        return {r["rel_path"]: r["sha256"] for r in rows}

    assert hashes(first) == hashes(second)
    assert set(hashes(first)) == {"native-a.pdf", "scan-b.pdf"}
    payload = json.dumps(hashes(first), sort_keys=True).encode("utf-8")
    assert hashlib.sha256(payload).hexdigest() == hashlib.sha256(
        json.dumps(hashes(second), sort_keys=True).encode("utf-8")
    ).hexdigest()


def test_proposed_requalification_manifest_is_current_and_not_authorized():
    """The new manifest is content-bound, current, and authorizes nothing."""
    from tools.v2_corrective_manifest import MANIFEST_PATH, main

    assert main(["--check"]) == 0, "the proposed manifest is reproducible and current"
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["status"] == "PROPOSED"
    assert "NONE" in manifest["authorization"]
    assert manifest["collection"]["sheets"] == 2
    # It must never be folded into the previously authorized live manifest.
    assert manifest["collection"]["content_fingerprint"] != (
        json.loads(
            (
                MANIFEST_PATH.parents[1] / "phase9" / "deepseek-qualification-manifest.json"
            ).read_text(encoding="utf-8")
        )["content"]["collection"]["content_fingerprint"]
    )
