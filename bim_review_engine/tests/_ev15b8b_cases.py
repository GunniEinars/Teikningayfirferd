"""Deterministic branch cases for EV-15B-8B (coverage limitation sentences).

Each case calls the real producer (:func:`build_coverage_summary`) on synthetic
persisted state and returns the limitation texts it emits in ``locale="en"``.
The golden captured BEFORE the conversion proves that the English bytes do not
change when the sentences move into the message catalogue.

Branch coverage (one case per sentence group):

* extraction failure / alternative read / pending and failed indexing;
* a coverage pass that is not final, pages missing from a pass, the merged
  current-pass projection and a run with no completeness rows at all;
* identity unresolved, ambiguous, insufficient, stale and competing title-block;
* unresolved references and document-completeness references;
* qualified measurement subjects (grid only, feature only, mixed, other class),
  withheld subjects, geometry-first correspondence and a scale contradiction;
* OCR-recovered values, geometry corroboration, comparison admission, stale OCR
  evidence and the two "required OCR region" states;
* a raster/OCR page without engineering apparatus, and the overall status
  sentences.

No real drawing, no installed database and no network is used: every input is
synthetic and deterministic.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

NUMBER = "77031-TC-902-20000-1-00-A41"
OTHER_NUMBER = "77031-TC-902-20000-1-00-A42"
SHA = "a" * 64


def _tmp() -> Path:
    return Path(tempfile.mkdtemp(prefix="ev15b8b-"))


# -- database helpers -------------------------------------------------------
def _coverage_db(prefix: str):
    from bim_engine.config import Config
    from bim_engine.storage import Database

    root = _tmp()
    cfg = Config(data_dir=root / "data", source_root="C:/ev15b8b")
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    return db, cfg


def _seed_pages(db, rel_paths, prefix: str):
    from tests._seed import seed_run

    pages = [{"rel_path": name, "spans": []} for name in rel_paths]
    return seed_run(db, pages, run_id=prefix, source_root="C:/ev15b8b")


def _page_sha(db, page_uid: str) -> str:
    row = db.conn.execute(
        "SELECT sha256 FROM pages WHERE page_uid = ?", (page_uid,)
    ).fetchone()
    return str(row["sha256"] if row is not None else SHA)


def _set_extraction(db, page_uid: str, status: str) -> None:
    db.conn.execute(
        "UPDATE pages SET extraction_status = ? WHERE page_uid = ?",
        (status, page_uid),
    )


def _set_index(db, run_id: str, page_uid: str, status: str) -> None:
    db.conn.execute(
        "INSERT INTO index_states(run_id, page_uid, status, rule_version) "
        "VALUES(?,?,?,?)",
        (run_id, page_uid, status, "test-index"),
    )


def _insert_pass(
    db,
    run_id: str,
    pass_id: str = "p1",
    *,
    status: str = "completed",
    feature_enabled: int = 0,
    policy_version: str = "policy-test",
    started_at: str = "2026-01-02T00:00:00+00:00",
    completed_at: str | None = "2026-01-02T00:05:00+00:00",
) -> None:
    db.conn.execute(
        "INSERT INTO analysis_run_passes(analysis_run_id, pass_id, feature_enabled, "
        "policy_version, status, started_at, completed_at, pages_evaluated) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (run_id, pass_id, feature_enabled, policy_version, status, started_at,
         completed_at, 0),
    )


def _insert_completeness(
    db,
    run_id: str,
    pass_id: str,
    page_uid: str,
    *,
    page_status: str = "fully_analyzed",
    identity_status: str = "not_evaluated",
    identity_applicability: str = "not_applicable",
    snapshot: dict | None = None,
    reasons: list | None = None,
    ocr_required: int = 0,
    regions_inspected_no_text: int = 0,
    regions_no_text: int = 0,
) -> None:
    db.conn.execute(
        "INSERT INTO analysis_run_pass_completeness("
        "analysis_run_id, pass_id, page_uid, source_file_sha256, generation_id, "
        "native_complete, ocr_required, ocr_complete, regions_total, "
        "regions_completed, regions_unread, regions_inspected_no_text, "
        "regions_no_text, page_status, identity_status, identity_applicability, "
        "engineering_analysis_status, reasons_json, identity_snapshot_json, "
        "updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            run_id,
            pass_id,
            page_uid,
            _page_sha(db, page_uid),
            "gen-1",
            1,
            ocr_required,
            0,
            regions_inspected_no_text + regions_no_text,
            0,
            0,
            regions_inspected_no_text,
            regions_no_text,
            page_status,
            identity_status,
            identity_applicability,
            "not_evaluated",
            json.dumps(reasons or []),
            None if snapshot is None else json.dumps(snapshot),
            "2026-01-02T00:01:00+00:00",
        ),
    )


def _insert_identity(db, run_id: str, page_uid: str, *, identifier: str = NUMBER,
                     created_at: str = "2026-01-01T00:00:00+00:00") -> None:
    db.conn.execute(
        "INSERT INTO drawing_identities(run_id, page_uid, identity_key, "
        "full_identifier, normalized_identifier, filename_identifier, "
        "titleblock_identifier, identifier_source, agreement, drawing_title, "
        "evidence_json, method, rule_version, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            run_id,
            page_uid,
            "id-1",
            identifier,
            identifier,
            identifier,
            identifier,
            "native",
            "agree",
            None,
            "{}",
            "test",
            "test-rules",
            created_at,
        ),
    )


def _insert_reference(db, run_id: str, page_uid: str, key: str, status: str) -> None:
    db.conn.execute(
        'INSERT INTO "references"(run_id, page_uid, reference_key, reference_type, '
        "raw_identifier, normalized_identifier, method, is_self_reference, "
        "resolution_status, rule_version, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (
            run_id,
            page_uid,
            key,
            "drawing_reference",
            OTHER_NUMBER,
            OTHER_NUMBER,
            "test",
            0,
            status,
            "test-rules",
            "2026-01-01T00:00:00+00:00",
        ),
    )


def _insert_finding(db, run_id: str, key: str, disposition: str) -> None:
    db.conn.execute(
        "INSERT INTO findings(run_id, detection_id, first_seen_detection_id, "
        "last_seen_detection_id, finding_fingerprint, rule_id, rule_version, "
        "rule_set_version, category, confidence, severity, title_is, summary_is, "
        "detail_is, comparison_json, created_at, updated_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            run_id,
            "det-" + key,
            "det-" + key,
            "det-" + key,
            key,
            "R-D1",
            "test",
            "test",
            "reference",
            "medium",
            "inquiry",
            "title",
            "summary",
            "detail",
            json.dumps({"disposition": disposition}),
            "2026-01-01T00:00:00+00:00",
            "2026-01-01T00:00:00+00:00",
        ),
    )


def _annotation(db, run_id: str, page_uid: str, key: str, evidence: dict,
                *, status: str = "supported") -> None:
    db.conn.execute(
        "INSERT INTO dimension_annotations(annotation_key, run_id, page_uid, stage, "
        "status, printed_text, printed_value, orientation, text_bbox_json, "
        "termination_json, alternatives_json, reason, evidence_json, "
        "extractor_version, created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            key,
            run_id,
            page_uid,
            "annotation",
            status,
            "1200",
            1200.0,
            "H",
            json.dumps([0, 0, 1, 1]),
            "{}",
            "[]",
            "test",
            json.dumps(evidence),
            "test",
            "2026-01-01T00:00:00+00:00",
        ),
    )


def _coverage_texts(db, run_id: str, **kwargs) -> dict[str, str]:
    from bim_engine.analysis_coverage import build_coverage_summary

    summary = build_coverage_summary(
        db, run_id, task_complete=True, locale="en", **kwargs
    )
    return {"limitations": "\n".join(summary.limitations)}


# -- cases ------------------------------------------------------------------
def _extraction_and_index() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-extract")
    run_id, mapping = _seed_pages(db, ["a.pdf", "b.pdf", "c.pdf", "d.pdf"], "ev15b8b-extract")
    _set_extraction(db, mapping["a.pdf"], "failed")
    _set_extraction(db, mapping["b.pdf"], "alternative_required")
    _set_index(db, run_id, mapping["c.pdf"], "pending")
    _set_index(db, run_id, mapping["d.pdf"], "failed")
    return _coverage_texts(db, run_id)


def _pass_and_missing_pages() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-pass")
    run_id, mapping = _seed_pages(db, ["a.pdf", "b.pdf"], "ev15b8b-pass")
    _insert_pass(db, run_id, status="running")
    _insert_completeness(db, run_id, "p1", mapping["a.pdf"])
    return _coverage_texts(db, run_id)


def _merged_missing_pages() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-merged")
    run_id, mapping = _seed_pages(db, ["a.pdf", "b.pdf"], "ev15b8b-merged")
    _insert_pass(db, run_id, feature_enabled=1, policy_version="policy-merge")
    _insert_completeness(db, run_id, "p1", mapping["a.pdf"])
    return _coverage_texts(db, run_id)


def _identity_states() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-identity")
    run_id, mapping = _seed_pages(
        db, ["a.pdf", "b.pdf", "c.pdf"], "ev15b8b-identity"
    )
    _insert_pass(db, run_id)
    _insert_completeness(
        db,
        run_id,
        "p1",
        mapping["a.pdf"],
        identity_status="unresolved",
        identity_applicability="applicable",
    )
    _insert_completeness(
        db,
        run_id,
        "p1",
        mapping["b.pdf"],
        identity_status="ambiguous",
        identity_applicability="applicable",
    )
    _insert_completeness(
        db,
        run_id,
        "p1",
        mapping["c.pdf"],
        identity_status="insufficient",
        identity_applicability="insufficient",
    )
    return _coverage_texts(db, run_id)


def _identity_stale() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-stale")
    run_id, mapping = _seed_pages(db, ["a.pdf"], "ev15b8b-stale")
    _insert_identity(db, run_id, mapping["a.pdf"])
    _insert_pass(db, run_id)
    _insert_completeness(
        db,
        run_id,
        "p1",
        mapping["a.pdf"],
        identity_status="resolved",
        identity_applicability="applicable",
    )
    return _coverage_texts(db, run_id)


def _identity_competing() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-competing")
    run_id, mapping = _seed_pages(db, ["a.pdf"], "ev15b8b-competing")
    page_uid = mapping["a.pdf"]
    snapshot = {
        "full_identifier": NUMBER,
        "titleblock_identifier": NUMBER,
        "agreement": "agree",
        "coverage_pass_id": "p1",
        "source_sha256": _page_sha(db, page_uid),
        "evidence_json": json.dumps(
            {
                "titleblock_evidence_origin": "native",
                "identifier_hypotheses": [
                    {
                        "admitted": True,
                        "source": "titleblock_label",
                        "value": NUMBER,
                        "normalized": NUMBER,
                        "evidence_origin": "native",
                    },
                    {
                        "admitted": True,
                        "source": "titleblock_spatial",
                        "value": OTHER_NUMBER,
                        "normalized": OTHER_NUMBER,
                        "evidence_origin": "ocr",
                    },
                ],
            }
        ),
    }
    _insert_pass(db, run_id)
    _insert_completeness(
        db,
        run_id,
        "p1",
        page_uid,
        identity_status="resolved",
        identity_applicability="applicable",
        snapshot=snapshot,
    )
    return _coverage_texts(db, run_id)


def _references() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-references")
    run_id, mapping = _seed_pages(db, ["a.pdf", "b.pdf"], "ev15b8b-references")
    _insert_reference(db, run_id, mapping["a.pdf"], "r1", "ambiguous")
    _insert_reference(db, run_id, mapping["a.pdf"], "r2", "unresolved")
    _insert_reference(db, run_id, mapping["b.pdf"], "r3", "resolved_unique")
    for index in range(3):
        _insert_finding(db, run_id, f"f{index}", "document_completeness")
    return _coverage_texts(db, run_id)


def _measurement_subject(classes: tuple[str, ...]) -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-subject")
    run_id, mapping = _seed_pages(db, ["a.pdf"], "ev15b8b-subject")
    for index, subject_class in enumerate(classes):
        _annotation(
            db,
            run_id,
            mapping["a.pdf"],
            f"ann-{index}",
            {
                "geometric_subject": {
                    "stage": "E",
                    "measurement_subject": {
                        "admission": "admitted",
                        "subject_class": subject_class,
                        "identity_key": f"k{index}",
                    },
                }
            },
        )
    return _coverage_texts(db, run_id)


def _measurement_withheld() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-withheld")
    run_id, mapping = _seed_pages(db, ["a.pdf"], "ev15b8b-withheld")
    _annotation(
        db,
        run_id,
        mapping["a.pdf"],
        "ann-1",
        {
            "geometric_subject": {
                "stage": "E",
                "measurement_subject": {
                    "admission": "withheld_geometry",
                    "subject_class": "grid_axis_span",
                    "refusal_reason": "geometry_not_independent",
                },
            }
        },
    )
    return _coverage_texts(db, run_id)


def _geometry_first_and_contradiction() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-geometry")
    run_id, mapping = _seed_pages(db, ["a.pdf"], "ev15b8b-geometry")
    _annotation(
        db,
        run_id,
        mapping["a.pdf"],
        "ann-1",
        {
            "candidate_selection": {"geometry_first_applied": True},
            "measurement_corroboration": {"status": "contradicted"},
        },
    )
    return _coverage_texts(db, run_id)


def _ocr_evidence() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-ocr")
    run_id, mapping = _seed_pages(db, ["a.pdf"], "ev15b8b-ocr")
    _annotation(
        db,
        run_id,
        mapping["a.pdf"],
        "ann-current",
        {
            "evidence_origin": "ocr",
            "ocr_engineering_version": "1.3.0",
            "ocr_provenance": {"observation_id": "o1"},
            "engineering_admission": "geometry_corroborated",
            "ocr_comparison_eligible": True,
        },
    )
    _annotation(
        db,
        run_id,
        mapping["a.pdf"],
        "ann-stale",
        {
            "evidence_origin": "ocr",
            "ocr_engineering_version": "1.2.0",
            "ocr_provenance": {"observation_id": "o2"},
            "engineering_admission": "geometry_corroborated",
            "ocr_comparison_eligible": True,
        },
    )
    return _coverage_texts(db, run_id)


def _raster_regions() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-raster")
    run_id, mapping = _seed_pages(db, ["a.pdf", "b.pdf"], "ev15b8b-raster")
    _insert_pass(db, run_id)
    _insert_completeness(
        db,
        run_id,
        "p1",
        mapping["a.pdf"],
        page_status="partially_analyzed",
        ocr_required=1,
        regions_no_text=1,
    )
    _insert_completeness(
        db,
        run_id,
        "p1",
        mapping["b.pdf"],
        page_status="partially_analyzed",
        ocr_required=1,
        regions_inspected_no_text=1,
    )
    return _coverage_texts(db, run_id, engineering_rules="complete")


def _no_pages_evaluated() -> dict[str, str]:
    db, _cfg = _coverage_db("ev15b8b-none")
    run_id, _mapping = _seed_pages(db, ["a.pdf", "b.pdf", "c.pdf"], "ev15b8b-none")
    return _coverage_texts(db, run_id, feature_enabled=True)


def _many_counts() -> dict[str, str]:
    """Several sentences at once with counts above one (and one missing group)."""
    db, _cfg = _coverage_db("ev15b8b-many")
    names = [f"p{index}.pdf" for index in range(1, 10)]
    run_id, mapping = _seed_pages(db, names, "ev15b8b-many")
    _set_extraction(db, mapping["p1.pdf"], "failed")
    _set_extraction(db, mapping["p2.pdf"], "failed")
    _set_extraction(db, mapping["p3.pdf"], "alternative_required")
    _set_extraction(db, mapping["p4.pdf"], "alternative_required")
    _set_index(db, run_id, mapping["p5.pdf"], "pending")
    _set_index(db, run_id, mapping["p6.pdf"], "failed")
    _insert_identity(db, run_id, mapping["p6.pdf"])
    _insert_pass(db, run_id, feature_enabled=1, policy_version="policy-many")
    for name in names[:6]:
        overrides: dict = {"identity_applicability": "not_applicable"}
        if name == "p1.pdf":
            overrides.update(ocr_required=1, regions_no_text=2)
        elif name == "p2.pdf":
            overrides.update(ocr_required=1, regions_inspected_no_text=3)
        elif name == "p5.pdf":
            overrides.update(
                identity_status="ambiguous", identity_applicability="applicable"
            )
        elif name == "p6.pdf":
            overrides.update(
                identity_status="resolved", identity_applicability="applicable"
            )
        _insert_completeness(db, run_id, "p1", mapping[name], **overrides)
    for index in range(3):
        _insert_reference(db, run_id, mapping["p1.pdf"], f"r{index}", "ambiguous")
    for index in range(4):
        _insert_finding(db, run_id, f"d{index}", "document_completeness")
    for index, subject_class in enumerate(
        ("grid_axis_span", "grid_axis_span", "grid_axis_span", "feature_span",
         "feature_span")
    ):
        _annotation(
            db,
            run_id,
            mapping["p5.pdf"],
            f"subject-{index}",
            {
                "geometric_subject": {
                    "stage": "E",
                    "measurement_subject": {
                        "admission": "admitted",
                        "subject_class": subject_class,
                        "identity_key": f"k{index}",
                    },
                }
            },
        )
    for index in range(3):
        _annotation(
            db,
            run_id,
            mapping["p1.pdf"],
            f"withheld-{index}",
            {
                "geometric_subject": {
                    "stage": "E",
                    "measurement_subject": {
                        "admission": "withheld_geometry",
                        "subject_class": "grid_axis_span",
                        "refusal_reason": "geometry_not_independent",
                    },
                }
            },
            status="refused",
        )
    for index in range(2):
        _annotation(
            db,
            run_id,
            mapping["p4.pdf"],
            f"geometry-{index}",
            {
                "candidate_selection": {"geometry_first_applied": True},
                "measurement_corroboration": {"status": "contradicted"},
            },
        )
    _annotation(
        db,
        run_id,
        mapping["p4.pdf"],
        "geometry-2",
        {"measurement_corroboration": {"status": "contradicted"}},
    )
    for index in range(4):
        _annotation(
            db,
            run_id,
            mapping["p3.pdf"],
            f"ocr-current-{index}",
            {
                "evidence_origin": "ocr",
                "ocr_engineering_version": "1.3.0",
                "ocr_provenance": {"observation_id": f"o{index}"},
                "engineering_admission": "geometry_corroborated",
                "ocr_comparison_eligible": True,
            },
        )
    for index in range(2):
        _annotation(
            db,
            run_id,
            mapping["p3.pdf"],
            f"ocr-stale-{index}",
            {
                "evidence_origin": "ocr",
                "ocr_engineering_version": "1.2.0",
                "ocr_provenance": {"observation_id": f"s{index}"},
                "engineering_admission": "geometry_corroborated",
                "ocr_comparison_eligible": True,
            },
        )
    return _coverage_texts(db, run_id, engineering_rules="complete")


CASES = {
    "extraction_and_index": _extraction_and_index,
    "pass_and_missing_pages": _pass_and_missing_pages,
    "merged_missing_pages": _merged_missing_pages,
    "identity_states": _identity_states,
    "identity_stale": _identity_stale,
    "identity_competing": _identity_competing,
    "references": _references,
    "measurement_grid_only": lambda: _measurement_subject(("grid_axis_span",)),
    "measurement_feature_only": lambda: _measurement_subject(("feature_span",)),
    "measurement_mixed": lambda: _measurement_subject(
        ("grid_axis_span", "feature_span")
    ),
    "measurement_other": lambda: _measurement_subject(("other_class",)),
    "measurement_withheld": _measurement_withheld,
    "geometry_first_and_contradiction": _geometry_first_and_contradiction,
    "ocr_evidence": _ocr_evidence,
    "raster_regions": _raster_regions,
    "no_pages_evaluated": _no_pages_evaluated,
    "many_counts": _many_counts,
}

NAMES = list(CASES)


def run_case(name: str) -> dict[str, str]:
    return dict(CASES[name]())
