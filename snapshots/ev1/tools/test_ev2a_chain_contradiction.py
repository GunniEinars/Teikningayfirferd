"""Unit tests for the EV-2A chain-localised contradiction count (synthetic data only)."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

import ev1c_diagnose as diagnose  # noqa: E402
import ev2a_chain_contradiction as ev2a  # noqa: E402

SCALE = 10
MM_PER_PT = 25.4 / 72.0 * SCALE


def _span(mm: float) -> float:
    return mm / MM_PER_PT


def _row(
    key: str,
    *,
    low: float,
    high: float,
    line: float,
    printed: float,
    span_mm: float,
    status: str = "supported",
    corroboration: str = "corroborated",
    value_free: bool = True,
    relative_error: float | None = 0.0,
    plausible: int = 1,
) -> dict:
    return {
        "annotation_key": key,
        "page_uid": "p1",
        "view_key": "v1",
        "orientation": "H",
        "declared_scale_denominator": SCALE,
        "printed_text": str(int(printed)),
        "printed_value": printed,
        "boundary0": low,
        "boundary1": high,
        "dimension_line": line,
        "span_pt": _span(span_mm),
        "text_bbox_json": json.dumps([10.0, 10.0, 20.0, 15.0]),
        "view_scale_status": "explicit",
        "view_assignment": "explicit",
        "unit_status": "inferred_construction_mm_convention",
        "printed_unit": "mm",
        "status": status,
        "termination_json": json.dumps(
            {
                "dimension_line": line,
                "ends": [{"point": [low, line]}, {"point": [high, line]}],
                "boundaries": [low, high],
            }
        ),
        "evidence_json": json.dumps(
            {
                "evidence_origin": "native",
                "candidate_selection": {
                    "plausible_geometry_count": plausible,
                    "geometry_stable": value_free,
                    "geometry_first_applied": False,
                    "subject_geometry_qualified": value_free,
                },
                "measurement_corroboration": {
                    "status": corroboration,
                    "relative_error_ratio": relative_error,
                },
            }
        ),
        "annotation_kind": "linear_dimension",
    }


def _chain_rows(
    *,
    second_corroboration: str = "contradicted",
    second_printed: float = 150.0,
    overall_printed: float = 3000.0,
    overall_corroboration: str = "corroborated",
    second_value_free: bool = True,
) -> list[dict]:
    return [
        _row(
            "a",
            low=0.0,
            high=50.0,
            line=100.0,
            printed=1500.0,
            span_mm=1500.0,
        ),
        _row(
            "b",
            low=50.0,
            high=100.0,
            line=100.0,
            printed=second_printed,
            span_mm=1500.0,
            status="ambiguous" if second_corroboration == "contradicted" else "supported",
            corroboration=second_corroboration,
            value_free=second_value_free,
            relative_error=9.0 if second_corroboration == "contradicted" else 0.0,
        ),
        _row(
            "o",
            low=0.0,
            high=100.0,
            line=120.0,
            printed=overall_printed,
            span_mm=3000.0,
            corroboration=overall_corroboration,
        ),
    ]


def _classify(rows: list[dict]) -> dict:
    readings = [
        reading
        for row in rows
        if (reading := ev2a.reading_from_row(row)) is not None
    ]
    chains, refused = ev2a.build_chains(readings)
    assert len(chains) == 1, (chains, refused)
    return ev2a.classify_chain(chains[0])


def test_signature_positive() -> None:
    block = _classify(_chain_rows())
    assert block["signature"] is True
    assert block["chain_class"] == ev2a.CHAIN_SIGNATURE
    assert block["contradicted"] == 1
    assert block["uncorroborated"] == 0
    assert block["restored_sum_ok"] is True


def test_negative_two_contradicted_members() -> None:
    rows = _chain_rows()
    rows[0] = _row(
        "a",
        low=0.0,
        high=50.0,
        line=100.0,
        printed=130.0,
        span_mm=1500.0,
        status="ambiguous",
        corroboration="contradicted",
        relative_error=10.5,
    )
    block = _classify(rows)
    assert block["signature"] is False
    assert block["chain_class"] == ev2a.CHAIN_TWO_OR_MORE_CONTRADICTED


def test_negative_overall_does_not_match_the_geometric_sum() -> None:
    block = _classify(_chain_rows(overall_printed=3400.0))
    assert block["signature"] is False
    assert block["chain_class"] == ev2a.CHAIN_ONE_CONTRADICTED_OVERALL_MISMATCH
    assert "overall_value_does_not_match_geometric_sum" in block["reasons"]


def test_negative_all_members_agree() -> None:
    block = _classify(
        _chain_rows(second_corroboration="corroborated", second_printed=1500.0)
    )
    assert block["signature"] is False
    assert block["chain_class"] == ev2a.CHAIN_ALL_MEMBERS_AGREE


def test_negative_contradicted_member_geometry_not_value_free() -> None:
    block = _classify(_chain_rows(second_value_free=False))
    assert block["signature"] is False
    assert "contradicted_member_geometry_not_value_free" in block["reasons"]


def test_chain_needs_contiguous_members() -> None:
    rows = _chain_rows()
    rows[1] = dict(rows[1], boundary0=60.0)
    rows[1]["termination_json"] = json.dumps(
        {"dimension_line": 100.0, "ends": [{"p": 1}, {"p": 2}], "boundaries": [60.0, 100.0]}
    )
    readings = [ev2a.reading_from_row(row) for row in rows]
    chains, refused = ev2a.build_chains([item for item in readings if item])
    assert chains == []
    assert sum(refused.values()) >= 1


def test_realised_delta_guard_accepts_every_typo_shape() -> None:
    token = "1500"
    for shape in ev2a.TYPO_SHAPES:
        new_token = ev2a.TYPO_BUILDERS[shape](token)
        assert new_token is not None, shape
        realised = abs(float(new_token) - float(token)) / float(token)
        assert realised > ev2a.LARGE_TYPO_RATIO, shape
        plan = {
            "class_name": "chain_member",
            "old_text": token,
            "new_text": new_token,
            "relative_delta": round(realised, 6),
        }
        assert diagnose.plan_realised_delta_ok(plan) is True, shape


def test_realised_delta_guard_rejects_a_stale_value_plan() -> None:
    # The EV-1C failure shape: the plan claims a tiny relative change but the
    # planted text is a different segment's value.
    plan = {
        "class_name": "chain_member",
        "old_text": "1500",
        "new_text": "420",
        "relative_delta": 0.0017,
    }
    assert diagnose.plan_realised_delta_ok(plan) is False


def test_wrong_digit_skips_a_value_inside_the_admission_band() -> None:
    # 1500 -> 1503 is inside 2 %, so the shape must not be used for this token.
    assert ev2a.wrong_digit("1500") != "1503"


def _database(tmp_path: Path, canary: str) -> Path:
    data_root = tmp_path / "data"
    data_root.mkdir()
    conn = sqlite3.connect(data_root / "bim_review.sqlite3")
    conn.executescript(
        """
        CREATE TABLE runs (run_id TEXT, created_at TEXT);
        CREATE TABLE run_pages (page_uid TEXT, run_id TEXT);
        CREATE TABLE dimension_annotations (
            annotation_key TEXT, run_id TEXT, page_uid TEXT,
            view_key TEXT, orientation TEXT, declared_scale_denominator INTEGER,
            printed_text TEXT, printed_value REAL, boundary0 REAL, boundary1 REAL,
            dimension_line REAL, span_pt REAL, text_bbox_json TEXT,
            view_scale_status TEXT, view_assignment TEXT, unit_status TEXT,
            printed_unit TEXT, status TEXT, termination_json TEXT, evidence_json TEXT,
            annotation_kind TEXT
        );
        """
    )
    conn.execute("INSERT INTO runs VALUES ('run', '1')")
    for page in ("p1", "p2"):
        conn.execute("INSERT INTO run_pages VALUES (?, 'run')", (page,))
    rows = _chain_rows()
    for row in rows:
        conn.execute(
            "INSERT INTO dimension_annotations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                row["annotation_key"],
                "run",
                row["page_uid"],
                row["view_key"],
                row["orientation"],
                row["declared_scale_denominator"],
                row["printed_text"] if row["annotation_key"] != "b" else canary,
                row["printed_value"],
                row["boundary0"],
                row["boundary1"],
                row["dimension_line"],
                row["span_pt"],
                row["text_bbox_json"],
                row["view_scale_status"],
                row["view_assignment"],
                row["unit_status"],
                row["printed_unit"],
                row["status"],
                row["termination_json"],
                row["evidence_json"],
                row["annotation_kind"],
            ),
        )
    conn.commit()
    conn.close()
    return data_root


def test_shadow_counts_only_and_never_copies_printed_text(tmp_path: Path) -> None:
    canary = "981273"
    data_root = _database(tmp_path, canary)
    payload = ev2a.read_run(data_root)
    block = ev2a.summarise_rows(payload["rows"], int(payload["pages"]))
    assert block["signature"] == 1
    assert block["pages"] == 2
    serialised = json.dumps(block)
    assert canary not in serialised
    assert ev2a.privacy_scan(block, [canary])["suspicious"] == 0


def test_assembled_result_has_no_drawing_text(tmp_path: Path) -> None:
    shadow_path = tmp_path / "shadow.json"
    shadow_path.write_text(
        json.dumps({"families": [], "totals": {"signature": 0}}), encoding="utf-8"
    )
    out_path = tmp_path / "results_2a.json"
    payload = ev2a.assemble(shadow_path, None, out_path)
    assert payload["privacy"]["suspicious"] == 0
    assert ev2a.privacy_scan(payload, ["1200"])["suspicious"] == 0


def test_published_result_is_counts_only() -> None:
    published = Path(__file__).resolve().parents[1] / "results_2a.json"
    if not published.exists():
        return
    payload = json.loads(published.read_text(encoding="utf-8"))
    strings: list[str] = []

    def walk(value):
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(payload)
    numeric_only = [text for text in strings if text.strip().lstrip("+-").isdigit()]
    dimension_like = [
        text
        for text in strings
        if len(text.split()) == 2 and text.split()[1] == "mm"
    ]
    assert numeric_only == []
    assert dimension_like == []
    assert payload["privacy"]["suspicious"] == 0
