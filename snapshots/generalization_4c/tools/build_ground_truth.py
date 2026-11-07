"""Build GENERALIZATION_4C_GROUND_TRUTH.json from disposable re-indexed rows.

The labels are the reviewer's reading of the printed value, the nearby printed
note and the recorded native geometry. The engine's stage/admission is included
only to show what the engine claimed; it is *not* the truth source. Coordinates
are stored-frame geometry, not drawing content, and no printed note text is
copied into the committed file.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
WORK = Path(os.environ.get("BIM_G4C_WORK_ROOT", r"C:\Users\goe\AppData\Local\Temp\kilo\generalization_4c\reindex"))
OUT = REPO / "GENERALIZATION_4C_GROUND_TRUTH.json"

# (case, page_index, printed_value, expected_stage) -> reviewer label.
CASES = {
    ("case-USK24030047", 2, 1146, "D"): {
        "label": "vertical extent between two structural lines in a section/elevation view",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_no_explicit_value_independent_subject",
        "reviewer_basis": "printed value, section heading, recorded line and both terminations",
    },
    ("case-USK24030047", 5, 100, "D"): {
        "label": "short thickness span in a cast slab/plate detail",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_value_dependent_note_pairing",
        "missed_semantic_note": "a nearby printed note names a cast floor slab, but binding it would pair the note with the dimension by printed value",
        "reviewer_basis": "printed value, nearby printed slab note, recorded line and both terminations",
    },
    ("case-USK24030047", 5, 120, "D"): {
        "label": "short thickness span in a cast slab/plate detail",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_value_dependent_note_pairing",
        "missed_semantic_note": "a nearby printed note names a cast floor slab; not bound without value pairing",
        "reviewer_basis": "printed value, nearby printed slab note, recorded line and both terminations",
    },
    ("case-USK24030047", 3, 30, "D"): {
        "label": "short steel-detail offset (plate/bolt detail)",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_no_explicit_value_independent_subject",
        "reviewer_basis": "printed value, steel-detail heading, recorded line and both terminations",
    },
    ("case-USK24030047", 3, 35, "D"): {
        "label": "short steel-detail offset (plate/bolt detail)",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_no_explicit_value_independent_subject",
        "reviewer_basis": "printed value, steel-detail heading, recorded line and both terminations",
    },
    ("case-USK23070155", 4, 1445, "D"): {
        "label": "same printed dimension in a duplicate submission of one sheet",
        "geometric_span_correct": True,
        "semantic_identity": "duplicate_submission_equality",
        "semantic_status": "existing_g4a_admitted_comparison",
        "reviewer_basis": "G4A independently established duplicate-submission pair; value and span agree at 1:50",
        "expected_comparison": "equal",
    },
    ("case-USK23020107", 3, 742, "D"): {
        "label": "vertical building dimension in a sheet with damaged text encoding",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_no_explicit_value_independent_subject",
        "reviewer_basis": "printed value and recorded native line/terminations; nearby notes are control glyphs and are not used",
    },
    ("case-USK23020107", 4, 1331, "D"): {
        "label": "horizontal building dimension in a damaged-encoding sheet",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_no_explicit_value_independent_subject",
        "reviewer_basis": "printed value and recorded native line/terminations",
    },
    ("case-USK23020107", 4, 5500, "D"): {
        "label": "overall horizontal building dimension",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_no_explicit_value_independent_subject",
        "reviewer_basis": "printed value, adjacent overall dimensions and recorded native line/terminations",
    },
    ("case-USK23020107", 2, 750, "D"): {
        "label": "vertical building dimension",
        "geometric_span_correct": True,
        "semantic_identity": None,
        "semantic_status": "withheld_no_explicit_value_independent_subject",
        "reviewer_basis": "printed value and recorded native line/terminations",
    },
    ("case-USK24030047", 2, 304, "B"): {
        "label": "dimension line and terminations exist, but no explicit local view scale",
        "geometric_span_correct": False,
        "semantic_identity": None,
        "semantic_status": "refused",
        "expected_refusal": "view_membership_or_view_scale_not_qualified",
        "reviewer_basis": "the page has no qualified view/scale at this location; converting points would be a page-global guess",
    },
    ("case-USK24030047", 2, 305, "B"): {
        "label": "dimension line and terminations exist, but no explicit local view scale",
        "geometric_span_correct": False,
        "semantic_identity": None,
        "semantic_status": "refused",
        "expected_refusal": "view_membership_or_view_scale_not_qualified",
        "reviewer_basis": "same as the 304 case",
    },
    ("case-USK24030047", 0, 600, "C"): {
        "label": "value not reproduced by the assigned 1:20 view scale",
        "geometric_span_correct": False,
        "semantic_identity": None,
        "semantic_status": "refused",
        "expected_refusal": "printed_value_does_not_agree_with_view_local_scale",
        "reviewer_basis": "independent arithmetic: recorded span at 1:20 does not reproduce 600 mm",
    },
    ("case-USK24030047", 5, 20, "C"): {
        "label": "20 mm steel-detail value not reproduced at the assigned 1:20 scale",
        "geometric_span_correct": False,
        "semantic_identity": None,
        "semantic_status": "refused",
        "expected_refusal": "printed_value_does_not_agree_with_view_local_scale",
        "reviewer_basis": "independent arithmetic: recorded span at 1:20 does not reproduce 20 mm",
    },
    ("case-USK23080234", 1, 700, "C"): {
        "label": "value not reproduced by the assigned 1:10 view scale",
        "geometric_span_correct": False,
        "semantic_identity": None,
        "semantic_status": "refused",
        "expected_refusal": "printed_value_does_not_agree_with_view_local_scale",
        "reviewer_basis": "independent arithmetic: recorded span at 1:10 does not reproduce 700 mm",
    },
    ("case-USK24020089", 6, 130, "C"): {
        "label": "value not reproduced by the assigned 1:20 view scale",
        "geometric_span_correct": False,
        "semantic_identity": None,
        "semantic_status": "refused",
        "expected_refusal": "printed_value_does_not_agree_with_view_local_scale",
        "reviewer_basis": "independent arithmetic: recorded span at 1:20 does not reproduce 130 mm",
    },
    ("case-USK23080234", 5, 500, "B"): {
        "label": "two unrelated 500 mm readings with no qualified local view scale",
        "geometric_span_correct": False,
        "semantic_identity": None,
        "semantic_status": "refused",
        "expected_refusal": "view_membership_or_view_scale_not_qualified",
        "reviewer_basis": "same printed value occurs more than once; no value-based subject is created",
    },
    ("case-USK24020089", 3, 250, "B"): {
        "label": "repeated 250 mm detail readings with no qualified local view scale",
        "geometric_span_correct": False,
        "semantic_identity": None,
        "semantic_status": "refused",
        "expected_refusal": "view_membership_or_view_scale_not_qualified",
        "reviewer_basis": "three 250 readings in one detail; no nearest-value subject is created",
    },
}

SYNTHETIC = [
    {
        "case": "synthetic-gutter-label",
        "label": "a vertical dimension line in a printed gutter whose two extension lines reach one view",
        "expected": "view_membership=dimension_line_geometry; stage D; admitted",
        "evidence": "tests/test_generalization_4c_subject_binding.py::test_gutter_label_is_attributed_from_its_dimension_geometry",
    },
    {
        "case": "synthetic-cross-view",
        "label": "a dimension line that terminates in two different views",
        "expected": "no view claimed; stage A/B; refused",
        "evidence": "tests/test_generalization_4c_subject_binding.py::test_dimension_connecting_two_views_is_not_recovered",
    },
    {
        "case": "synthetic-same-value-different-span",
        "label": "two different geometric spans printing the same value",
        "expected": "different value-independent identity keys; no merged subject",
        "evidence": "tests/test_generalization_4c_subject_binding.py::test_different_geometric_spans_keep_different_identity_for_the_same_value",
    },
    {
        "case": "synthetic-same-span-different-value",
        "label": "the same geometric span with two different printed values",
        "expected": "same identity key; competing-value conflict is recorded, not silently resolved",
        "evidence": "tests/test_generalization_4c_subject_binding.py::test_identity_key_does_not_depend_on_printed_value",
    },
]


def main() -> int:
    out_cases = []
    for (case, page_index, value, stage), label in CASES.items():
        db_path = WORK / case / "bim_review.sqlite3"
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        rows = []
        for row in conn.execute(
            "SELECT da.*, rp.page_index, rf.sha256 AS source_sha256, p.rotation "
            "FROM dimension_annotations da "
            "JOIN run_pages rp ON rp.page_uid=da.page_uid "
            "JOIN run_files rf ON rf.run_file_id=rp.run_file_id "
            "JOIN pages p ON p.page_uid=da.page_uid "
            "WHERE da.printed_value=? AND rp.page_index=?",
            (value, page_index),
        ):
            try:
                evidence = json.loads(row["evidence_json"] or "{}")
            except ValueError:
                continue
            subject = evidence.get("geometric_subject") or {}
            if subject.get("stage") != stage:
                continue
            term = json.loads(row["termination_json"] or "{}")
            rows.append((row, subject, term))
        if not rows:
            raise SystemExit(f"ground-truth row not found: {case} p{page_index} {value} {stage}")
        row, subject, term = rows[0]
        geometric = subject.get("geometric_subject") or {}
        out_cases.append(
            {
                "case": case,
                "page_index": page_index,
                "rotation": row["rotation"],
                "source_sha256": row["source_sha256"],
                "printed_value": row["printed_value"],
                "unit": "mm",
                "declared_local_scale": row["declared_scale_denominator"],
                "span_pt": row["span_pt"],
                "recomputed_span_mm": geometric.get("span_mm"),
                "recomputation": (
                    "span_pt x (25.4/72) x local_scale_denominator; the printed value is not used"
                ),
                "dimension_line": term.get("dimension_line"),
                "measured_boundaries": term.get("boundaries"),
                "terminations": [(end or {}).get("kind") for end in (term.get("ends") or [])],
                "coordinate_frame": "stored CropBox frame (unrotated)",
                "engine_stage": subject.get("stage"),
                "engine_admission": subject.get("admission"),
                "engine_admission_reason": subject.get("admission_reason"),
                "engine_view_assignment": row["view_assignment"],
                **label,
            }
        )
        conn.close()

    payload = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4C independent subject ground truth",
        "truth_source": (
            "reviewer reading of the printed value, nearby printed note and the "
            "recorded native dimension geometry; engine stage/admission is recorded "
            "for comparison and is not the truth source"
        ),
        "families": sorted({item["case"] for item in out_cases}),
        "cases": out_cases,
        "synthetic_adversarial": SYNTHETIC,
        "notes": [
            "Coordinates are stored-frame geometry, not drawing content.",
            "No client drawing text, project name, address or rendered image is stored.",
            "A qualified geometric span (stage D) is not an engineering property or a building-element identity.",
            "Semantic stage E is withheld unless an explicit value-independent printed subject exists.",
        ],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} ({len(out_cases)} real cases, {len(SYNTHETIC)} synthetic)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
