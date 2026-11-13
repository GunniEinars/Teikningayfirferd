"""Unit tests for the EV-1B ledger builder (counts and labels only)."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev1b_ledger as ledger


def _candidate(
    page: int,
    identity: str,
    detectable: bool,
    class_name: str = "unlabelled_dimension",
    variants: int = 2,
) -> ledger.Candidate:
    return ledger.Candidate(
        family="f",
        class_name=class_name,
        page_uid=f"page-{page}",
        rel_path="doc.pdf",
        page_index=page,
        bbox=[10.0, 10.0, 20.0, 15.0],
        old_text="2000",
        identity=identity,
        identity_scope="test",
        detectable_in_principle=detectable,
        detectability_reason="test",
        variants=[{"magnitude": "inside" if index == 0 else "outside", "new_text": "x"} for index in range(variants)],
    )


def test_magnitude_variants_inside_and_outside() -> None:
    variants = ledger._magnitude_variants(
        "2000", tolerance=0.02, inside=20.0, outside=200.0
    )
    assert [item["magnitude"] for item in variants] == ["inside", "outside"]
    assert variants[0]["new_text"] == "2020"
    assert variants[1]["new_text"] == "2200"
    for item in variants:
        assert item["new_text"] != "2000"


def test_exact_and_code_variants_target_the_right_token() -> None:
    text = "Steypuhulur: 40 mm, 30 mm"
    start = text.index("40")
    variants = ledger._exact_variants_at(text, start, start + 2, (1.0, 5.0))
    assert variants[0]["new_text"] == "Steypuhulur: 41 mm, 30 mm"
    assert variants[1]["new_text"] == "Steypuhulur: 45 mm, 30 mm"

    code = "C30/37"
    code_variants = ledger._code_variants_at(code, 0, len(code))
    assert code_variants[0]["new_text"] == "C30/38"


def test_batches_respect_page_and_identity_distinctness_and_limit() -> None:
    plans = []
    index = 0
    for page in range(1, 6):
        for identity in ("A", "B"):
            index += 1
            plans.append(
                {
                    "mutation_id": f"m{index}",
                    "page_uid": f"page-{page}",
                    "identity": identity,
                }
            )
    batches = ledger._batches(plans, limit=8)
    for batch in batches:
        pages = [plan["page_uid"] for plan in batch]
        identities = [plan["identity"] for plan in batch]
        assert len(pages) == len(set(pages))
        assert len(identities) == len(set(identities))
        assert len(batch) <= 8
    assert sum(len(batch) for batch in batches) == len(plans)


def test_stratified_pick_alternates_detectable_and_undetectable_and_spreads_pages() -> None:
    pool = []
    for page in range(6):
        pool.append(_candidate(page, f"d-{page}", True, "element_mark_dimension"))
        pool.append(_candidate(page, f"u-{page}", False, "element_mark_dimension"))
    picked = ledger._stratified_pick(
        {"element_mark_dimension": pool}, per_family=4, per_class=4
    )
    assert len(picked) == 4
    assert {item.page_index for item in picked} == {0, 1}
    assert any(item.detectable_in_principle for item in picked)
    assert any(not item.detectable_in_principle for item in picked)


def _build_family_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE runs (run_id TEXT, created_at TEXT);
        CREATE TABLE run_files (run_file_id INTEGER PRIMARY KEY, rel_path TEXT);
        CREATE TABLE run_pages (
            page_uid TEXT, run_id TEXT, run_file_id INTEGER, page_index INTEGER
        );
        CREATE TABLE dimension_annotations (
            annotation_key TEXT, run_id TEXT, page_uid TEXT, printed_text TEXT,
            printed_value REAL, text_bbox_json TEXT, status TEXT, property_name TEXT,
            annotation_kind TEXT, comparison_eligible INTEGER, reason TEXT,
            evidence_json TEXT, association_json TEXT, orientation TEXT
        );
        CREATE TABLE dimension_chains (
            chain_key TEXT, run_id TEXT, page_uid TEXT, element_mark TEXT,
            value REAL, validation_status TEXT, tag_bbox_json TEXT,
            evidence_text TEXT, chain_json TEXT
        );
        CREATE TABLE text_spans (
            span_id INTEGER PRIMARY KEY, page_uid TEXT, text TEXT,
            x0 REAL, y0 REAL, x1 REAL, y1 REAL
        );
        """
    )
    conn.execute("INSERT INTO runs VALUES ('run-1', '2026-01-01')")
    conn.execute("INSERT INTO run_files VALUES (1, 'doc.pdf')")
    for page in range(3):
        conn.execute(
            "INSERT INTO run_pages VALUES (?, 'run-1', 1, ?)", (f"page-{page}", page)
        )
    # Same element mark on two sheets -> detectable.
    for page in (0, 1):
        evidence = {
            "mark_association": {
                "status": "associated",
                "subject_identifier": "TYPELEVEL:U2",
            },
            "dimension_line": 100.0 + page,
            "boundaries": [10.0, 30.0],
            "span_pt": 20.0,
        }
        conn.execute(
            "INSERT INTO dimension_annotations "
            "(annotation_key, run_id, page_uid, printed_text, printed_value, "
            "text_bbox_json, status, property_name, annotation_kind, "
            "comparison_eligible, reason, evidence_json) "
            "VALUES (?, 'run-1', ?, '2000', 2000, "
            "'[10,10,20,15]', 'supported', 'marked_element_extent', "
            "'linear_dimension', 1, '', ?)",
            (f"a-{page}", f"page-{page}", json.dumps(evidence)),
        )
    # No printed mark, geometry only on one sheet -> undetectable.
    evidence = {
        "dimension_line": 300.0,
        "boundaries": [50.0, 70.0],
        "span_pt": 20.0,
    }
    conn.execute(
        "INSERT INTO dimension_annotations "
        "(annotation_key, run_id, page_uid, printed_text, printed_value, "
        "text_bbox_json, status, property_name, annotation_kind, "
        "comparison_eligible, reason, evidence_json) "
        "VALUES ('a-2', 'run-1', 'page-2', '1500', "
        "1500, '[40,10,50,15]', 'supported', 'measured_extent_along_annotation_axis', "
        "'linear_dimension', 1, '', ?)",
        (json.dumps(evidence),),
    )
    # Same chain identity on two pages -> detectable.
    for page in (0, 1):
        conn.execute(
            "INSERT INTO dimension_chains VALUES (?, 'run-1', ?, 'U1', 2000, 'admitted', "
            "'[60,60,70,65]', '2000', ?)",
            (
                f"c-{page}",
                f"page-{page}",
                json.dumps({"text": "2000", "value": 2000}),
            ),
        )
    conn.commit()
    conn.close()


def test_build_family_labels_detectability_and_builds_distinct_batches(tmp_path: Path) -> None:
    db_path = tmp_path / "bim_review.sqlite3"
    _build_family_db(db_path)
    entry = {
        "family": "synthetic",
        "indexed": True,
        "pdf": {"native_pages": 3},
        "data_root": str(tmp_path),
    }
    result = ledger.build_family(entry, per_family=12, per_class=3)
    assert result["included"] is True
    assert result["pages"] == 3
    plans = result["plans"]
    detectable = [plan for plan in plans if plan["detectable_in_principle"]]
    undetectable = [plan for plan in plans if not plan["detectable_in_principle"]]
    assert detectable
    assert undetectable
    batches = ledger._batches(plans)
    for batch in batches:
        assert len({plan["page_uid"] for plan in batch}) == len(batch)
        assert len({plan["identity"] for plan in batch}) == len(batch)
        assert len(batch) <= 8


def test_summary_projection_has_no_text_fields() -> None:
    candidate = _candidate(0, "TYPELEVEL:U2", True, "element_mark_dimension")
    safe = candidate.safe()
    assert "old_text" not in safe
    assert "new_text" not in safe
    assert "TYPELEVEL:U2" not in json.dumps(safe)
