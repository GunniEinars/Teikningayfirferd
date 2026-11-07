"""GENERALIZATION-4A duplicate-submission correspondence tests.

Two layers of proof:

* a production pipeline run (real extraction → indexing → detection) with
  synthetic PDFs, where the persisted native title-block/geometry/annotation
  evidence is seeded to isolate the correspondence rule;
* the actual production comparison path, durable comparison row, review-contract
  projection and both PDF report kinds.

The fixtures are synthetic. They prove admission, value-blind subject identity,
persistence and fail-closed refusal behaviour, not real-world drawing accuracy.
The real archive pair is exercised by ``snapshots/generalization_4a/tools/``.
"""

from __future__ import annotations

import json
import sqlite3
import zlib
from datetime import datetime, timezone
from pathlib import Path

import fitz
import pytest

from bim_engine.constants import (
    INDEX_RULE_VERSION,
    REVIEW_ACCEPTED,
    REVIEW_KIND_VISUAL,
)
from bim_engine.spatial_geometry import SPATIAL_GEOMETRY_VERSION
from bim_engine.detection import DetectionController
from bim_engine.duplicate_submission import (
    DUPLICATE_SUBMISSION_SCOPE,
    DUPLICATE_SUBMISSION_VERSION,
    DUP_PAIR_AMBIGUOUS_GEOMETRY,
    DUP_PAIR_ANNOTATION_SCALE_CONFLICT,
    DUP_PAIR_COMPETING_CANDIDATE,
    DUP_PAIR_DATE_AMBIGUOUS,
    DUP_PAIR_DATE_NOT_DISTINCT,
    DUP_PAIR_NO_MATCHING_GEOMETRY,
    DUP_PAIR_PRINTED_IDENTITY_CONFLICT,
    DUP_PAIR_PROJECT_AUTHORITY_UNPROVEN,
    DUP_PAIR_SAME_PHYSICAL_SOURCE,
    DUP_PAIR_STRUCTURAL_BELOW_FLOOR,
    find_duplicate_submission_correspondences,
)
from bim_engine.index_store import stable_hash
from bim_engine.native_dimension_comparison import (
    NATIVE_DIMENSION_COMPARISON_VERSION,
    run_native_dimension_comparison,
)
from bim_engine.report_pdf import ReportOptions, build_review_report_pdf
from bim_engine.review_contract import build_review_contract
from bim_engine.review_mutation import apply_review
from tests._pdf_fixture import drawing_pdf, run_pdf_run


W, H = 1191.0, 842.0


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pdf(number: str):
    return lambda path: drawing_pdf(
        path, number=number, dimensions=((300.0, "1445"),), deterministic=True
    )


def _stroke_set(offset: float = 0.0, count: int = 24):
    out = []
    for index in range(count):
        x = 80.0 + index * 17.0 + offset
        out.append(
            {
                "k": "s",
                "x0": round(x, 2),
                "y0": 120.0,
                "x1": round(x, 2),
                "y1": 720.0,
                "w": 1.0,
            }
        )
    return out


def _seed_evidence(
    db,
    run_id: str,
    mapping: dict[str, str],
    *,
    dates: tuple[str, ...] = ("01.01.2024", "02.01.2024"),
    project: tuple[str, ...] | None = None,
    title: tuple[str, ...] | None = None,
    value: tuple[float, ...] | None = None,
    same_source_sha: bool = False,
    origin: str = "native",
    printed_identifier: str | tuple[str | None, ...] | None = None,
    geometry_offsets: tuple[float, ...] | None = None,
    dimension_offsets: tuple[float, ...] | None = None,
    extra_source_ambiguity: bool = False,
    declared_scale: int = 50,
    annotation_origin: str = "native",
) -> None:
    rels = sorted(mapping)
    pages = [mapping[rel] for rel in rels]
    project_values = project or tuple("SYNTH-PROJ" for _ in pages)
    title_values = title or tuple(
        "SKJALAHEITI TEIKNINGAR | SYNTH - SAME DRAWING" for _ in pages
    )
    values = value or tuple(1445.0 for _ in pages)
    offsets = geometry_offsets or tuple(0.0 for _ in pages)
    dim_offsets = dimension_offsets or tuple(0.0 for _ in pages)
    printed_values = (
        printed_identifier
        if isinstance(printed_identifier, tuple)
        else tuple(printed_identifier for _ in pages)
    )

    db.conn.execute("DELETE FROM titleblock_fields WHERE run_id = ?", (run_id,))
    db.conn.execute("DELETE FROM drawing_identities WHERE run_id = ?", (run_id,))
    db.conn.execute("DELETE FROM dimension_annotations WHERE run_id = ?", (run_id,))
    db.conn.execute("DELETE FROM page_geometry WHERE page_uid IN (%s)" % ",".join("?" for _ in pages), pages)
    if same_source_sha:
        sha = db.conn.execute(
            "SELECT sha256 FROM run_files WHERE run_id = ? ORDER BY run_file_id LIMIT 1",
            (run_id,),
        ).fetchone()[0]
        db.conn.execute(
            "UPDATE run_files SET sha256 = ? WHERE run_id = ?", (sha, run_id)
        )
    for index, (rel, page_uid) in enumerate(zip(rels, pages)):
        fields = {
            "project_number": project_values[index],
            "drawing_title": title_values[index],
            "scale": "1:50",
            "date": f"HANNA AF | {dates[index]} | VJ",
        }
        for key, value_text in fields.items():
            db.conn.execute(
                "INSERT INTO titleblock_fields "
                "(run_id, page_uid, field_key, field_value, label_text, method, "
                "confidence, field_key_hash) VALUES (?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    page_uid,
                    key,
                    value_text,
                    key,
                    "native_text",
                    1.0,
                    stable_hash("g4a-field", run_id, page_uid, key),
                ),
            )
        evidence = {
            "titleblock_field_origins": {
                "project_number": origin,
                "drawing_title": origin,
                "scale": origin,
                "date": origin,
            },
            "titleblock_evidence_origin": origin,
            "ocr_only_titleblock_identity": origin == "ocr",
        }
        db.conn.execute(
            "INSERT INTO drawing_identities "
            "(run_id, page_uid, identity_key, full_identifier, "
            "normalized_identifier, filename_identifier, titleblock_identifier, "
            "identifier_source, agreement, drawing_title, drawing_type, "
            "drawing_category, discipline, revision_issue, scale, confidence, "
            "evidence_json, method, rule_version, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                page_uid,
                stable_hash("g4a-identity", run_id, page_uid),
                None,
                None,
                Path(rel).stem,
                printed_values[index],
                "none",
                "none",
                "SKJALAHEITI TEIKNINGAR",
                "Grunnteikning",
                "Grunnmynd",
                None,
                None,
                "1:50",
                1.0,
                json.dumps(evidence, ensure_ascii=False),
                "native_titleblock",
                INDEX_RULE_VERSION,
                _now(),
            ),
        )
        geometry = zlib.compress(
            json.dumps(_stroke_set(offsets[index])).encode("utf-8")
        )
        db.conn.execute(
            "DELETE FROM page_geometry WHERE page_uid = ?", (page_uid,)
        )
        db.conn.execute(
            "INSERT INTO page_geometry "
            "(page_uid, geometry_version, primitive_count, geometry_blob, created_at) "
            "VALUES (?,?,?,?,?)",
            (
                page_uid,
                SPATIAL_GEOMETRY_VERSION,
                len(_stroke_set(offsets[index])),
                geometry,
                _now(),
            ),
        )
        dimension_line = 1245.66 + dim_offsets[index]
        annotation_rows = [
            (
                stable_hash("g4a-annotation", run_id, page_uid, dimension_line),
                dimension_line,
                values[index],
            )
        ]
        if extra_source_ambiguity and index == 0:
            annotation_rows.append(
                (
                    stable_hash("g4a-annotation", run_id, page_uid, dimension_line + 0.1),
                    dimension_line + 0.1,
                    values[index],
                )
            )
        for annotation_key, line, printed_value in annotation_rows:
            annotation_evidence = {
                "page_role": "drawing",
                "coordinate_orientation": "V",
                "engineering_orientation": "H",
                "declared_scales": [declared_scale],
                "unit": "mm",
                "unit_status": "inferred_construction_mm_convention",
                "evidence_origin": annotation_origin,
                "notation_kind": "linear_dimension",
                "text_bbox": [1258.409, 2418.88, 1267.121, 2438.256],
                "page_rotation": 0,
            }
            db.conn.execute(
                "INSERT INTO dimension_annotations "
                "(annotation_key, run_id, page_uid, stage, status, printed_text, "
                "printed_value, orientation, text_bbox_json, dimension_line, "
                "boundary0, boundary1, span_pt, implied_mm_per_pt, "
                "declared_scale_denominator, scale_error, scale_agreement, "
                "termination_json, alternatives_json, association_json, "
                "note_binding_json, linkage_json, property_name, element_type, "
                "identity_scope, comparison_eligible, reason, evidence_json, "
                "extractor_version, created_at, view_key, view_assignment, "
                "view_scale_status, applicable_scales_json, scale_authority, "
                "printed_unit, unit_status, annotation_kind, property_status) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    annotation_key,
                    run_id,
                    page_uid,
                    "dimension_annotations",
                    "supported",
                    f"{printed_value:g}",
                    printed_value,
                    "H",
                    json.dumps([1258.409, 2418.88, 1267.121, 2438.256]),
                    line,
                    2387.9199,
                    2469.8198,
                    81.8999,
                    None,
                    declared_scale,
                    0.0,
                    1,
                    "[]",
                    "[]",
                    None,
                    None,
                    None,
                    "layout_corresponding_extent",
                    "duplicate_submission_layout",
                    "type_level",
                    1,
                    "fixture",
                    json.dumps(annotation_evidence, ensure_ascii=False),
                    "2.10.0",
                    _now(),
                    stable_hash("g4a-view", page_uid),
                    "page_scope",
                    "explicit",
                    json.dumps([declared_scale]),
                    "drawing_identity",
                    None,
                    "inferred_construction_mm_convention",
                    "linear_dimension",
                    "resolved",
                ),
            )
    db.conn.execute(
        "INSERT INTO index_run_meta "
        "(run_id, rule_version, profile, started_at, completed_at, status, digest, notes) "
        "VALUES (?,?,?,?,?,?,?,?) "
        "ON CONFLICT(run_id) DO UPDATE SET rule_version=excluded.rule_version, "
        "status=excluded.status, digest=excluded.digest",
        (
            run_id,
            INDEX_RULE_VERSION,
            "auto",
            _now(),
            _now(),
            "completed",
            "fixture-index-digest",
            None,
        ),
    )
    db.conn.commit()


def _run_fixture(tmp_path: Path, *, count: int = 2, **seed):
    pdfs = {f"sheet-{index}.pdf": _pdf(str(9000 + index)) for index in range(count)}
    db, cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    _seed_evidence(db, run_id, mapping, **seed)
    cfg.native_dimension_comparison_enabled = True
    detection = DetectionController(db, cfg).detect(run_id)
    return detection, db, cfg, run_id, mapping


def _report(detection) -> dict:
    return dict(detection.native_dimension_comparison or {})


def _comparisons(db, run_id: str):
    db.conn.row_factory = sqlite3.Row
    return [
        (dict(row), json.loads(row["deterministic_json"] or "{}"))
        for row in db.conn.execute(
            "SELECT * FROM visual_comparisons WHERE run_id = ?", (run_id,)
        )
    ]


def _findings(db, run_id: str):
    db.conn.row_factory = sqlite3.Row
    return [
        dict(row)
        for row in db.conn.execute(
            "SELECT * FROM visual_findings WHERE run_id = ?", (run_id,)
        )
    ]


def test_equal_duplicate_submission_is_admitted_persisted_and_projected(tmp_path):
    detection, db, _cfg, run_id, _mapping = _run_fixture(tmp_path)
    try:
        report = _report(detection)
        assert report["duplicate_submission_status"] == "completed"
        assert report["duplicate_submission_version"] == DUPLICATE_SUBMISSION_VERSION
        assert report["duplicate_submission_pairs_admitted"] == 1
        assert report["duplicate_submission_pairs_refused"] == 0
        assert report["duplicate_submission_equal_comparisons"] == 1
        assert report["duplicate_submission_different_comparisons"] == 0
        assert report["duplicate_submission_findings"] == 0
        assert report["engineering_complete"] is True
        assert report["duplicate_submission_calibration"]["sufficient_alone"] is False

        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        row, payload = comparisons[0]
        assert row["comparison_state"] == "comparable_equal"
        assert payload["scope"] == DUPLICATE_SUBMISSION_SCOPE
        assert payload["pipeline"] == "v1_duplicate_submission"
        assert payload["classification"] == "duplicate_submission_layout"
        assert payload["correspondence_basis"]
        assert payload["duplicate_submission"]["not_a_drawing_identity"] is True
        assert (
            payload["duplicate_submission"]["authoritative_drawing_number"] is False
        )
        assert payload["duplicate_submission"]["printed_sheet_identifier"] is None
        assert payload["duplicate_submission"]["attribution_consistent"] is True
        assert payload["duplicate_submission"]["value_independent_identity"] is True
        assert payload["source"]["value"] == 1445.0
        assert payload["target"]["value"] == 1445.0
        for side in ("source", "target"):
            geometry = payload[side]["evidence_geometry"]
            assert geometry["kind"] == "duplicate_submission_layout_dimension"
            assert geometry["evidence_bbox"]
            assert geometry["text_bbox"]
            assert geometry["dimension_line"] == pytest.approx(1245.66)
            assert geometry["boundaries"] == pytest.approx([2387.9199, 2469.8198])
            assert geometry["declared_scale"] == 50
        assert _findings(db, run_id) == []

        contract = build_review_contract(db, run_id)
        comparisons_projection = contract["comparisons"]
        assert comparisons_projection["count"] == 1
        item = comparisons_projection["items"][0]
        assert item["scope"] == DUPLICATE_SUBMISSION_SCOPE
        assert item["duplicate_submission"]["not_a_drawing_identity"] is True
        assert item["source_side"]["pdf"]["rel_path"]
        assert item["target_side"]["pdf"]["rel_path"]
        assert item["source_value_normalized"] == 1445.0
        assert item["target_value_normalized"] == 1445.0

        output = tmp_path / "report.pdf"
        build_review_report_pdf(
            db,
            run_id,
            options=ReportOptions(scope="all", include_evidence=False),
            output_path=output,
        )
        doc = fitz.open(output)
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        assert "Tvítekin innsending" in text
        assert "1445" in text
    finally:
        db.close()


def test_changed_value_inquiry_keeps_human_review_workflow(tmp_path):
    detection, db, _cfg, run_id, _mapping = _run_fixture(
        tmp_path, value=(1445.0, 1500.0)
    )
    try:
        finding = _findings(db, run_id)[0]
        outcome = apply_review(
            db,
            run_id=run_id,
            finding_kind=REVIEW_KIND_VISUAL,
            finding_id=finding["visual_finding_id"],
            new_status=REVIEW_ACCEPTED,
            note="Skoðað: hvor innsendingin er gild.",
            reviewed_by="g4a-test",
            expected_revision=finding["review_revision"],
        )
        assert outcome.new_status == REVIEW_ACCEPTED
        contract = build_review_contract(db, run_id)
        finding_item = next(
            item
            for item in contract["findings"]
            if item.get("finding_id") == finding["visual_finding_id"]
        )
        assert finding_item["review_status"] == REVIEW_ACCEPTED
        assert (
            finding_item["duplicate_submission"]["not_a_drawing_identity"]
            is True
        )
        # The decision is durable and the finding identity/value pair is stable.
        again = build_review_contract(db, run_id)
        assert again["findings"][0]["review_status"] == REVIEW_ACCEPTED
    finally:
        db.close()


def test_equal_native_printed_identifier_is_corroboration_not_a_promotion(tmp_path):
    detection, db, _cfg, run_id, _mapping = _run_fixture(
        tmp_path, printed_identifier="9001"
    )
    try:
        report = _report(detection)
        assert report["duplicate_submission_pairs_admitted"] == 1
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        _row, payload = comparisons[0]
        duplicate = payload["duplicate_submission"]
        # The identity layer already resolved the same native printed number.
        assert duplicate["authoritative_drawing_number"] is True
        assert duplicate["printed_sheet_identifier"] == "9001"
        # The correspondence itself is still not a drawing identity and was not
        # silently promoted from the candidate pair.
        assert duplicate["not_a_drawing_identity"] is True
        assert duplicate["printed_identity_is_correspondence"] is False
        assert duplicate["identity"]["printed_sheet_identifier"] == "9001"
    finally:
        db.close()


def test_value_independent_changed_value_is_a_different_comparison_and_inquiry(tmp_path):
    detection, db, _cfg, run_id, _mapping = _run_fixture(
        tmp_path, value=(1445.0, 1500.0)
    )
    try:
        report = _report(detection)
        assert report["duplicate_submission_pairs_admitted"] == 1
        assert report["duplicate_submission_different_comparisons"] == 1
        assert report["duplicate_submission_findings"] == 1
        comparisons = _comparisons(db, run_id)
        assert len(comparisons) == 1
        row, payload = comparisons[0]
        assert row["comparison_state"] == "comparable_different"
        assert payload["classification"] == "duplicate_submission_change"
        assert payload["source"]["value"] == 1445.0
        assert payload["target"]["value"] == 1500.0
        # The value-blind subject identity is unchanged by the value difference.
        assert payload["element_identifier"].startswith(
            "TYPELEVEL:DUPLICATE_SUBMISSION:"
        )
        assert "1445" not in payload["element_identifier"]
        assert "1500" not in payload["element_identifier"]
        findings = _findings(db, run_id)
        assert len(findings) == 1
        finding = findings[0]
        assert finding["severity"] == "inquiry"
        assert "tvítekin" in finding["title_is"].casefold()
        assert "hönnunarvilla" in finding["detail_is"].casefold()
    finally:
        db.close()


@pytest.mark.parametrize(
    "seed, expected_reason, expected_field",
    [
        ({"project": ("P-1", "P-2")}, None, "pairs_considered"),
        ({"title": ("TITLE ONE", "TITLE TWO")}, None, "pairs_considered"),
        ({"dates": ("01.01.2024", "01.01.2024")}, DUP_PAIR_DATE_NOT_DISTINCT, "refusal"),
        (
            {"dates": ("01.01.2024 / 02.01.2024", "03.01.2024")},
            DUP_PAIR_DATE_AMBIGUOUS,
            "refusal",
        ),
        ({"same_source_sha": True}, DUP_PAIR_SAME_PHYSICAL_SOURCE, "refusal"),
        (
            {"origin": "ocr"},
            DUP_PAIR_PROJECT_AUTHORITY_UNPROVEN,
            "refusal",
        ),
        (
            {"printed_identifier": ("9001", None)},
            DUP_PAIR_PRINTED_IDENTITY_CONFLICT,
            "refusal",
        ),
        (
            {"geometry_offsets": (0.0, 500.0)},
            DUP_PAIR_STRUCTURAL_BELOW_FLOOR,
            "screened",
        ),
        (
            {"dimension_offsets": (0.0, 10.0)},
            DUP_PAIR_NO_MATCHING_GEOMETRY,
            "refusal",
        ),
        (
            {"extra_source_ambiguity": True},
            DUP_PAIR_AMBIGUOUS_GEOMETRY,
            "refusal",
        ),
    ],
)
def test_independently_labelled_negative_cases_are_refused(
    tmp_path, seed, expected_reason, expected_field
):
    detection, db, _cfg, run_id, _mapping = _run_fixture(tmp_path, **seed)
    try:
        report = _report(detection)
        assert report["duplicate_submission_pairs_admitted"] == 0
        assert report["duplicate_submission_equal_comparisons"] == 0
        assert report["duplicate_submission_different_comparisons"] == 0
        assert _findings(db, run_id) == []
        if expected_field == "refusal":
            assert report["duplicate_submission_pairs_refused"] >= 1
            assert expected_reason in report["duplicate_submission_refusal_counts"]
        elif expected_field == "screened":
            assert report["duplicate_submission_pairs_refused"] == 0
            assert expected_reason in report["duplicate_submission_screened_counts"]
            assert report["engineering_complete"] is True
        else:
            assert report["duplicate_submission_pairs_considered"] == 0
        assert _comparisons(db, run_id) == []
    finally:
        db.close()


def test_ocr_only_dimension_geometry_is_not_used(tmp_path):
    detection, db, _cfg, run_id, _mapping = _run_fixture(
        tmp_path, annotation_origin="ocr"
    )
    try:
        report = _report(detection)
        # OCR-only evidence is stale under the current evidence contract, so the
        # comparison pass defers instead of treating OCR text as native geometry.
        assert report["status"] == "deferred_evidence_incompatible"
        assert report["duplicate_submission_pairs_admitted"] == 0
        assert report["duplicate_submission_equal_comparisons"] == 0
        assert report["engineering_complete"] is False
        assert _findings(db, run_id) == []
        assert _comparisons(db, run_id) == []
    finally:
        db.close()


def test_conflicting_annotation_scale_is_not_compared(tmp_path):
    detection, db, _cfg, run_id, _mapping = _run_fixture(
        tmp_path, declared_scale=100
    )
    try:
        report = _report(detection)
        assert report["duplicate_submission_pairs_admitted"] == 0
        assert (
            report["duplicate_submission_annotation_refusal_counts"].get(
                DUP_PAIR_ANNOTATION_SCALE_CONFLICT
            )
            >= 1
        )
        assert report["duplicate_submission_refusal_counts"].get(
            DUP_PAIR_NO_MATCHING_GEOMETRY
        ) == 1
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_competing_candidate_sheets_are_ambiguous_and_refused(tmp_path):
    detection, db, _cfg, run_id, _mapping = _run_fixture(
        tmp_path,
        count=3,
        dates=("01.01.2024", "02.01.2024", "03.01.2024"),
    )
    try:
        report = _report(detection)
        assert report["duplicate_submission_pairs_admitted"] == 0
        assert report["duplicate_submission_refusal_counts"].get(
            DUP_PAIR_COMPETING_CANDIDATE
        ) == 3
        assert _findings(db, run_id) == []
    finally:
        db.close()


def test_missing_source_identity_is_not_invented(tmp_path):
    detection, db, cfg, run_id, mapping = _run_fixture(tmp_path)
    try:
        # Remove every title-block field and identity row: the source has no
        # project/title/scale identity. No correspondence may be invented.
        db.conn.execute("DELETE FROM titleblock_fields WHERE run_id = ?", (run_id,))
        db.conn.execute("DELETE FROM drawing_identities WHERE run_id = ?", (run_id,))
        db.conn.commit()
        result = find_duplicate_submission_correspondences(db, run_id)
        assert result.status == "not_applicable"
        assert result.correspondences == ()
        assert result.pairs_considered == 0
    finally:
        db.close()


def test_same_physical_source_imported_twice_is_screened(tmp_path):
    db, cfg, run_id, mapping = run_pdf_run(
        tmp_path,
        {"a.pdf": _pdf("9000"), "b.pdf": _pdf("9001")},
    )
    try:
        _seed_evidence(db, run_id, mapping, same_source_sha=True)
        result = find_duplicate_submission_correspondences(db, run_id)
        # Both run_files now carry the same SHA-256. The adapter must not turn a
        # re-import of identical bytes into a comparison.
        assert result.correspondences == ()
        assert (
            result.screened_counts.get(DUP_PAIR_SAME_PHYSICAL_SOURCE) == 1
            or result.refusal_counts.get(DUP_PAIR_SAME_PHYSICAL_SOURCE) == 1
        )
    finally:
        db.close()
