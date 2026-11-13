"""Unit tests for the EV-1C contradiction shadow count (synthetic data only)."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev1c_shadow_count as shadow  # noqa: E402


def _row(**overrides):
    row = {
        "annotation_key": "a1",
        "page_uid": "p1",
        "printed_text": "1200",
        "status": "ambiguous",
        "text_bbox": [10.0, 10.0, 20.0, 15.0],
        "evidence_json": json.dumps(
            {
                "unit": "mm",
                "declared_scales": [{"denominator": 50}],
                "candidate_selection": {
                    "plausible_geometry_count": 1,
                    "geometry_stable": True,
                },
                "measurement_corroboration": {
                    "status": "contradicted",
                    "measured_span_mm": 1000.0,
                    "printed_value_mm": 1200.0,
                    "tolerance_ratio": 0.02,
                },
            }
        ),
        "termination_json": json.dumps(
            {
                "dimension_line": 10.0,
                "ends": [[0.0, 10.0], [100.0, 10.0]],
                "boundaries": [0.0, 100.0],
            }
        ),
    }
    row.update(overrides)
    return row


def test_signature_positive_when_the_printed_value_contradicts_the_span() -> None:
    assert shadow.carries_signature(_row())
    components = shadow.signature_components(_row())
    assert all(components.values())


def test_signature_negative_when_the_value_matches_the_span() -> None:
    row = _row()
    evidence = json.loads(row["evidence_json"])
    evidence["measurement_corroboration"]["status"] = "corroborated"
    row["evidence_json"] = json.dumps(evidence)
    assert not shadow.carries_signature(row)
    assert not shadow.signature_components(row)["measurement_contradicted"]


def test_signature_negative_without_one_declared_scale() -> None:
    row = _row()
    evidence = json.loads(row["evidence_json"])
    evidence["declared_scales"] = []
    row["evidence_json"] = json.dumps(evidence)
    assert not shadow.carries_signature(row)
    assert not shadow.signature_components(row)["one_declared_scale"]


def test_signature_negative_with_a_competing_plausible_line() -> None:
    row = _row()
    evidence = json.loads(row["evidence_json"])
    evidence["candidate_selection"]["plausible_geometry_count"] = 2
    row["evidence_json"] = json.dumps(evidence)
    assert not shadow.carries_signature(row)
    assert not shadow.signature_components(row)["unique_plausible_line"]


def test_signature_requires_a_missing_or_observed_status_and_two_terminations() -> None:
    supported = _row(status="supported")
    assert not shadow.carries_signature(supported)
    row = _row()
    termination = json.loads(row["termination_json"])
    termination["ends"] = [[0.0, 10.0]]
    row["termination_json"] = json.dumps(termination)
    assert not shadow.carries_signature(row)


def _inventory(tmp_path: Path, canary: str) -> Path:
    data_root = tmp_path / "data"
    data_root.mkdir()
    conn = sqlite3.connect(data_root / "bim_review.sqlite3")
    conn.executescript(
        """
        CREATE TABLE runs (run_id TEXT, created_at TEXT);
        CREATE TABLE run_pages (page_uid TEXT, run_id TEXT);
        CREATE TABLE dimension_annotations (
            annotation_key TEXT, run_id TEXT, page_uid TEXT,
            text_bbox_json TEXT, printed_text TEXT, status TEXT,
            evidence_json TEXT, termination_json TEXT
        );
        """
    )
    conn.execute("INSERT INTO runs VALUES ('run', '1')")
    conn.execute("INSERT INTO run_pages VALUES ('p1', 'run')")
    conn.execute("INSERT INTO run_pages VALUES ('p2', 'run')")
    row = _row(printed_text=canary)
    conn.execute(
        "INSERT INTO dimension_annotations VALUES (?,?,?,?,?,?,?,?)",
        (
            row["annotation_key"],
            "run",
            row["page_uid"],
            json.dumps(row["text_bbox"]),
            row["printed_text"],
            row["status"],
            row["evidence_json"],
            row["termination_json"],
        ),
    )
    conn.commit()
    conn.close()
    inventory = tmp_path / "inventory.json"
    inventory.write_text(
        json.dumps(
            {
                "families": [
                    {
                        "family": "synthetic",
                        "indexed": True,
                        "data_root": str(data_root),
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    return inventory


def test_shadow_output_is_counts_only_and_never_copies_printed_text(tmp_path: Path) -> None:
    canary = "981273"
    inventory = _inventory(tmp_path, canary)
    payload = shadow.unmutated_counts(inventory)
    assert payload["totals"]["signature"] == 1
    assert payload["totals"]["pages"] == 2
    serialised = json.dumps(payload)
    assert canary not in serialised
    assert shadow.privacy_scan(payload, [canary])["suspicious"] == 0
