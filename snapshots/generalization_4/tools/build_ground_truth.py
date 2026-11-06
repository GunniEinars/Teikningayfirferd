"""Assemble GENERALIZATION_4_GROUND_TRUTH.json from independently checked rows.

The observable coordinates/values are pulled from the unchanged baseline
databases for exact provenance, but every engineering label (subject,
comparison justification, refusal reason) is an independent judgement recorded
here. The source PDFs were rendered and inspected; the PDF SHA-256 values come
from the committed corpus manifest. This is not a complete answer key and does
not support precision/recall.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3

ROOT = r"C:\Users\goe\Build\drawing-corpus\generalization-1\analysis\baseline-final\data"
MANIFEST = os.path.join(os.path.dirname(__file__), "..", "..", "..", "REAL_WORLD_CORPUS_MANIFEST.json")

# (case_id, page prefix, printed value, occurrence index, independent label)
SAMPLES = [
    (
        "case-USK23070155", "c589cd76", "1445", 0,
        {
            "source_pdf_sha256": "e17575ce64934b35a56db6ae847e8d48ecb95515df963100ea9787b0981334f8",
            "printed_scale": "1:50",
            "engineering_subject": "water-system 2nd-floor plan dimension at the identical layout position",
            "identity_basis": "same printed project number and drawing title (raw values withheld from committed evidence; verified against the source PDF), same scale, distinct printed date/archive submission, identical dimension-line and boundary coordinates",
            "comparison_justified": True,
            "integrated_in_production": False,
            "note": "One side of the only proven duplicate-submission comparison.",
        },
    ),
    (
        "case-USK23070155", "ca4b65e2", "1445", 0,
        {
            "source_pdf_sha256": "16a545672ab1ce142f9efaf503f7406eca46173de1d7a030c34269e3f9c601c8",
            "printed_scale": "1:50",
            "engineering_subject": "water-system 2nd-floor plan dimension at the identical layout position",
            "identity_basis": "same printed project number and drawing title (raw values withheld from committed evidence; verified against the source PDF), same scale, distinct printed date/archive submission, identical dimension-line and boundary coordinates",
            "comparison_justified": True,
            "integrated_in_production": False,
            "note": "Other side of the only proven duplicate-submission comparison; comparator outcome equal (1445 = 1445).",
        },
    ),
    (
        "case-USK24030047", "e6e6f011", "2155", 0,
        {
            "source_pdf_sha256": "0a3ebf049e6a6ff1bbf2b77943ac80aa857d51e6a8fd24244640bfdecd62da04",
            "printed_scale": "1:20",
            "engineering_subject": "overall gable-section height (upper section)",
            "identity_basis": "the second 2155 reading is in the same merged page view; the two sections have different native structure (page-structure Jaccard 0.956 but section-cluster Jaccard 0.698)",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "view_authority",
            "note": "Visually the two gable sections are similar but not congruent; treating them as the same subject is not proven.",
        },
    ),
    (
        "case-USK24030047", "e6e6f011", "2550", 0,
        {
            "source_pdf_sha256": "0a3ebf049e6a6ff1bbf2b77943ac80aa857d51e6a8fd24244640bfdecd62da04",
            "printed_scale": "1:20",
            "engineering_subject": "central bay width in a gable section",
            "identity_basis": "only one 2550 reading; no second value-independent subject in a distinct view",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "engineering_identity",
            "note": "Unique structural boundaries at both ends, but no second qualified subject.",
        },
    ),
    (
        "case-USK24030047", "e6e6f011", "371", 0,
        {
            "source_pdf_sha256": "0a3ebf049e6a6ff1bbf2b77943ac80aa857d51e6a8fd24244640bfdecd62da04",
            "printed_scale": "1:20",
            "engineering_subject": "end-post offset in a gable section",
            "identity_basis": "four 371 readings share one merged page view; no distinct view authority and no printed subject identity",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "view_authority",
            "note": "Correctly refused: two sections were not separated by the view detector.",
        },
    ),
    (
        "case-USK24030047", "e6e6f011", "1624", 0,
        {
            "source_pdf_sha256": "0a3ebf049e6a6ff1bbf2b77943ac80aa857d51e6a8fd24244640bfdecd62da04",
            "printed_scale": "1:20",
            "engineering_subject": "clear span between gable posts (one of four readings)",
            "identity_basis": "same merged page view; no value-independent cross-view identity",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "view_authority",
            "note": "A duplicated-looking value is not identity.",
        },
    ),
    (
        "case-USK23020107", "cd6f4e7c", "8185", 0,
        {
            "source_pdf_sha256": "decafa97af6022aa12c249ca69edb0491c35c14d94ba014a899098aef36ab5b9",
            "printed_scale": "1:50",
            "engineering_subject": "utility-run span between two printed nodes",
            "identity_basis": "endpoint labels are control-glyph data from a Type0 Identity-H subset with no ToUnicode map; no machine-readable printed identifier",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "engineering_identity",
            "note": "The printed value and geometry are recoverable; the node identity is not.",
        },
    ),
    (
        "case-USK23020107", "cd6f4e7c", "6574", 0,
        {
            "source_pdf_sha256": "decafa97af6022aa12c249ca69edb0491c35c14d94ba014a899098aef36ab5b9",
            "printed_scale": "1:50",
            "engineering_subject": "utility-run span between two printed nodes",
            "identity_basis": "same opaque label font; the same raw glyph run also occurs elsewhere, so it is not a unique identifier",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "engineering_identity",
            "note": "Same value 6574 appears on another sheet, but the label token is not a proven identifier.",
        },
    ),
    (
        "case-USK23020107", "923bf3e0", "6574", 0,
        {
            "source_pdf_sha256": "decafa97af6022aa12c249ca69edb0491c35c14d94ba014a899098aef36ab5b9",
            "printed_scale": "1:50",
            "engineering_subject": "utility-run span between two printed nodes",
            "identity_basis": "same opaque label font; no machine-readable identifier",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "engineering_identity",
            "note": "Candidate pair with cd6f4e7c 6574; refused for lack of identity.",
        },
    ),
    (
        "case-USK23070155", "dd30058a", "1350", 0,
        {
            "source_pdf_sha256": "e17575ce64934b35a56db6ae847e8d48ecb95515df963100ea9787b0981334f8",
            "printed_scale": "1:50",
            "engineering_subject": "plan dimension; candidate equal to another page",
            "identity_basis": "same scale and boundaries, but the dimension line is offset 1.32 pt and the printed project/title identity conditions were not met",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "engineering_identity",
            "note": "Near-duplicate layout candidate; not admitted by the strict duplicate-submission rule.",
        },
    ),
    (
        "case-USK23070155", "e6267cec", "1350", 0,
        {
            "source_pdf_sha256": "e17575ce64934b35a56db6ae847e8d48ecb95515df963100ea9787b0981334f8",
            "printed_scale": "1:50",
            "engineering_subject": "plan dimension; candidate equal to another page",
            "identity_basis": "same scale and boundaries, but the dimension line is offset 1.32 pt and the printed project/title identity conditions were not met",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "engineering_identity",
            "note": "Companion side of the refused 1350 candidate.",
        },
    ),
    (
        "case-USK23080234", "623f8826", "600", 0,
        {
            "source_pdf_sha256": "f8935e559db301c8311d865bdb5aedbd90d8235d18dec90b328c07f8f8d404cf",
            "printed_scale": "not resolved",
            "engineering_subject": "unresolved; the extension lines terminate in free space (possibly rebar spacing or a callout)",
            "identity_basis": "no view-local scale declaration; no structural boundary at both ends",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "scale_authority",
            "note": "The correct refusal is visible: scale and subject are both missing.",
        },
    ),
    (
        "case-USK24030047", "b287f28d", "145", 0,
        {
            "source_pdf_sha256": "0a3ebf049e6a6ff1bbf2b77943ac80aa857d51e6a8fd24244640bfdecd62da04",
            "printed_scale": "1:10",
            "engineering_subject": "timber wall/roof construction layer thickness",
            "identity_basis": "local detail dimension; no second qualified view subject",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "engineering_identity",
            "note": "Material thickness is not a cross-view comparison subject on this sheet.",
        },
    ),
    (
        "case-USK24030047", "b287f28d", "110", 0,
        {
            "source_pdf_sha256": "0a3ebf049e6a6ff1bbf2b77943ac80aa857d51e6a8fd24244640bfdecd62da04",
            "printed_scale": "1:10",
            "engineering_subject": "timber wall/roof construction layer thickness",
            "identity_basis": "local detail dimension; no second qualified view subject",
            "comparison_justified": False,
            "integrated_in_production": False,
            "refusal_stage": "engineering_identity",
            "note": "Local detail dimensions are retained as evidence, not compared.",
        },
    ),
]


def _rows(case, prefix, value):
    path = os.path.join(ROOT, case, "bim_review.sqlite3")
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        return [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM dimension_annotations WHERE page_uid LIKE ? "
                "AND printed_text = ? ORDER BY text_bbox_json",
                (prefix + "%", value),
            )
        ]
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    samples = []
    for case, prefix, value, occurrence, label in SAMPLES:
        label = dict(label)
        rows = _rows(case, prefix, value)
        if not rows:
            continue
        row = rows[min(occurrence, len(rows) - 1)]
        samples.append(
            {
                "case_id": case,
                "page_uid": row["page_uid"],
                "source_pdf_sha256": label.pop("source_pdf_sha256"),
                "printed_value": row["printed_text"],
                "printed_scale": label.pop("printed_scale"),
                "engineering_orientation": row["orientation"],
                "stage": row["stage"],
                "status": row["status"],
                "dimension_line_pt": row["dimension_line"],
                "boundaries_pt": [row["boundary0"], row["boundary1"]],
                "span_pt": row["span_pt"],
                "declared_scale_denominator": row["declared_scale_denominator"],
                "scale_error": row["scale_error"],
                "view_key": row["view_key"],
                "annotation_key": row["annotation_key"],
                **label,
            }
        )
    output = {
        "schema_version": "1.0.0",
        "scope": "GENERALIZATION-4 bounded independently labelled sample",
        "not_a_complete_answer_key": True,
        "method": (
            "The source PDFs were rendered and inspected; the printed values and "
            "stored-frame coordinates were cross-checked with the source PDF text "
            "layer. Engineering subject/identity labels are the author's bounded "
            "judgement and require technical-drafter confirmation where marked "
            "comparison_justified=false. No label was generated from a comparison "
            "prediction."
        ),
        "reviewer_requirement": (
            "A qualified technical drafter or engineer must confirm the positive "
            "duplicate-submission equality and the negative subject labels before "
            "any precision/recall claim."
        ),
        "positive_comparison": {
            "case_id": "case-USK23070155",
            "source_page_uid": "c589cd76abb75a94fc1b7ab5cb1f736ea45f052af5e0ba600e124b82e41be9b4",
            "target_page_uid": "ca4b65e29192ff4417e29cadc5cb0fc8e18f2a585581a2893faaa386169f1211",
            "printed_value": "1445",
            "unit": "mm",
            "outcome": "equal",
            "identity_basis": "same printed project number and drawing title, same scale, distinct printed dates/source files, identical dimension geometry",
            "comparator": "unchanged skill_dimension.compare_dimension_pairs",
            "integrated_in_production": False,
        },
        "metrics_policy": {
            "precision_recall": "not computed",
            "reason": (
                "The sample is deliberately bounded and the negative labels are "
                "author judgements, not a complete independent answer key. One "
                "positive equality is proven; it cannot support a precision or "
                "recall estimate."
            ),
        },
        "samples": samples,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(output, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(f"wrote {len(samples)} samples to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
