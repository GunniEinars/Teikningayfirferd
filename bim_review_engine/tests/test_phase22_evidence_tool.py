"""Phase 22 evidence tool guards: subset determinism and scan fail-closed."""

from __future__ import annotations

from types import SimpleNamespace

from bim_engine.storage import Database
from tests._seed import seed_run, title_block_spans
from tools.phase22_reference_evidence import (
    _scan_identifier_false_negatives,
    _select_subsets,
)

SOURCE = "77031-TC-902-20000-1-00-A41"


def _groups():
    groups = []
    for index, category in enumerate(
        [
            "referenced_target_not_supplied",
            "referenced_identifier_variant_supplied",
            "target_view_not_located",
            "source_view_not_grounded",
        ]
    ):
        for occurrence in range(3):
            groups.append(
                SimpleNamespace(
                    issue_key=f"{category}-{occurrence}-{index}",
                    category=category,
                )
            )
    return groups


def test_subsets_are_deterministic_and_disjoint():
    first = _select_subsets(_groups(), count=6)
    second = _select_subsets(_groups(), count=6)
    assert [group.issue_key for group in first[0]] == [
        group.issue_key for group in second[0]
    ]
    assert [group.issue_key for group in first[1]] == [
        group.issue_key for group in second[1]
    ]
    reviewed = {group.issue_key for group in first[0]}
    held_out = {group.issue_key for group in first[1]}
    assert reviewed.isdisjoint(held_out)
    assert len(reviewed) == 6
    assert len(held_out) == 6


def test_identifier_scan_fails_closed_when_pdfs_cannot_be_opened(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    run_id, mapping = seed_run(
        db,
        [{"rel_path": "missing.pdf", "spans": title_block_spans(SOURCE)}],
        run_id="run-phase22-scan",
        source_root=str(tmp_path / "empty-root"),
    )
    page_map = {
        page_uid: {
            "rel_path": "missing.pdf",
            "page_index": 0,
            "sha256": "0" * 64,
            "size_bytes": 1,
            "frame": {},
        }
        for page_uid in mapping.values()
    }
    db.close()

    scan = _scan_identifier_false_negatives(
        data_dir=data_dir,
        run_id=run_id,
        source_root=tmp_path / "empty-root",
        page_map=page_map,
    )
    assert scan["passed"] is False
    assert scan["pages_scanned"] == 0
    assert scan["pages_skipped"]
    assert scan["direct_identifier_occurrences"] == 0


def test_identifier_scan_rejects_hash_mismatch(tmp_path):
    import fitz

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    db = Database(data_dir / "bim_review.sqlite3")
    db.init_schema()
    source_root = tmp_path / "source-root"
    source_root.mkdir()
    pdf_path = source_root / "source.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), SOURCE)
    doc.save(str(pdf_path))
    doc.close()
    run_id, mapping = seed_run(
        db,
        [{"rel_path": "source.pdf", "spans": title_block_spans(SOURCE)}],
        run_id="run-phase22-scan-mismatch",
        source_root=str(source_root),
    )
    page_map = {
        page_uid: {
            "rel_path": "source.pdf",
            "page_index": 0,
            "sha256": "0" * 64,
            "size_bytes": pdf_path.stat().st_size,
            "frame": {},
        }
        for page_uid in mapping.values()
    }
    db.close()
    scan = _scan_identifier_false_negatives(
        data_dir=data_dir,
        run_id=run_id,
        source_root=source_root,
        page_map=page_map,
    )
    assert scan["passed"] is False
    assert scan["pages_scanned"] == 0
    assert any(
        "hash" in skipped["reason"] for skipped in scan["pages_skipped"]
    )
