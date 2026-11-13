"""Unit tests for the EV-2B targeted plants and drift classification (synthetic only)."""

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
import ev2b_targeted_plants as ev2b  # noqa: E402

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
    plausible: int = 1,
    view_scale_status: str = "explicit",
    view_assignment: str = "explicit",
    unit_status: str = "inferred_construction_mm_convention",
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
        "view_scale_status": view_scale_status,
        "view_assignment": view_assignment,
        "unit_status": unit_status,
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
                    "relative_error_ratio": 0.0,
                },
            }
        ),
        "annotation_kind": "linear_dimension",
    }


def _chain_rows(
    *,
    second_corroboration: str = "corroborated",
    second_status: str = "supported",
) -> list[dict]:
    return [
        _row("a", low=0.0, high=50.0, line=100.0, printed=1500.0, span_mm=1500.0),
        _row(
            "b",
            low=50.0,
            high=100.0,
            line=100.0,
            printed=1500.0,
            span_mm=1500.0,
            status=second_status,
            corroboration=second_corroboration,
        ),
        _row(
            "o",
            low=0.0,
            high=100.0,
            line=120.0,
            printed=3000.0,
            span_mm=3000.0,
        ),
    ]


def _readings(rows: list[dict]) -> tuple[list[ev2a.Reading], dict[str, ev2a.Reading]]:
    readings = [
        reading
        for row in rows
        if (reading := ev2a.reading_from_row(row)) is not None
    ]
    return readings, {reading.annotation_key: reading for reading in readings}


def _single_chain(rows: list[dict]) -> ev2a.GeometricChain:
    readings, _ = _readings(rows)
    chains, refused = ev2a.build_chains(readings)
    assert len(chains) == 1, (chains, refused)
    return chains[0]


# --- targeting rule --------------------------------------------------------


def test_targeting_accepts_all_members_agree_chain() -> None:
    rows = _chain_rows()
    chain = _single_chain(rows)
    readings, reading_by_key = _readings(rows)
    row_by_key = {row["annotation_key"]: row for row in rows}
    assert ev2b.chain_is_targetable(chain) is True
    members = ev2b.targetable_members(chain, row_by_key, reading_by_key)
    assert [member.annotation_key for member in members] == ["a", "b"]
    assert all(member.value_free for member in members)
    assert len(readings) == 3


def test_targeting_rejects_a_chain_that_is_not_all_members_agree() -> None:
    block = ev2b.classify_chain_class(
        _single_chain(_chain_rows(second_corroboration="not_independently_established"))
    )
    assert block == ev2a.CHAIN_NO_CONTRADICTION_OTHER_UNCORROBORATED
    signature_chain = _single_chain(
        _chain_rows(second_corroboration="contradicted", second_status="ambiguous")
    )
    assert ev2b.classify_chain_class(signature_chain) == ev2a.CHAIN_SIGNATURE
    readings, reading_by_key = _readings(_chain_rows())
    row_by_key = {row["annotation_key"]: row for row in _chain_rows()}
    assert ev2b.chain_is_targetable(signature_chain) is False
    assert ev2b.targetable_members(signature_chain, row_by_key, reading_by_key) == []


def test_targeting_rejects_rows_outside_the_rule_while_the_chain_stays_agree() -> None:
    for mutation in (
        {"status": "ambiguous"},
        {"plausible": 2},
        {"value_free": False},
    ):
        rows = _chain_rows()
        rows[0] = _row(
            "a",
            low=0.0,
            high=50.0,
            line=100.0,
            printed=1500.0,
            span_mm=1500.0,
            **mutation,
        )
        chain = _single_chain(rows)
        _, reading_by_key = _readings(rows)
        row_by_key = {row["annotation_key"]: row for row in rows}
        assert ev2b.chain_is_targetable(chain) is True, mutation
        members = ev2b.targetable_members(chain, row_by_key, reading_by_key)
        assert "a" not in [member.annotation_key for member in members], mutation


def test_member_is_targetable_requires_all_four_conditions() -> None:
    row = _row("a", low=0.0, high=50.0, line=100.0, printed=1500.0, span_mm=1500.0)
    _, reading_by_key = _readings([row])
    reading = reading_by_key["a"]
    assert ev2b.member_is_targetable(row, reading) is True
    for patch, expected in (
        ({"status": "ambiguous"}, False),
        ({"plausible": 2}, False),
        ({"value_free": False}, False),
        ({"corroboration": "not_independently_established"}, False),
    ):
        mutated = _row(
            "a",
            low=0.0,
            high=50.0,
            line=100.0,
            printed=1500.0,
            span_mm=1500.0,
            **patch,
        )
        _, mutated_readings = _readings([mutated])
        assert ev2b.member_is_targetable(mutated, mutated_readings["a"]) is expected, patch


# --- drift classification --------------------------------------------------

IDENTITY = _row("a", low=0.0, high=50.0, line=100.0, printed=1500.0, span_mm=1500.0)


def test_drift_none_when_fields_are_unchanged() -> None:
    block = ev2b.classify_drift(IDENTITY, dict(IDENTITY), "1500", "1600")
    assert block["drift"] == ev2b.DRIFT_NONE
    assert block["text_length_preserved"] is True


def test_drift_extent_shifted_when_boundary_or_span_moves() -> None:
    shifted = dict(IDENTITY, boundary1=50.5)
    block = ev2b.classify_drift(IDENTITY, shifted, "1500", "1600")
    assert block["drift"] == ev2b.DRIFT_EXTENT
    assert block["qualification_lost"] is False
    span_shifted = dict(IDENTITY, span_pt=float(IDENTITY["span_pt"]) + 0.5)
    assert (
        ev2b.classify_drift(IDENTITY, span_shifted, "1500", "1600")["drift"]
        == ev2b.DRIFT_EXTENT
    )
    # A change below the tolerance is not a shift.
    tiny = dict(IDENTITY, boundary1=50.005)
    assert ev2b.classify_drift(IDENTITY, tiny, "1500", "1600")["drift"] == ev2b.DRIFT_NONE


def test_drift_qualification_lost_when_the_row_leaves_the_reconstruction() -> None:
    mutated = _row(
        "a",
        low=0.0,
        high=50.0,
        line=100.0,
        printed=1600.0,
        span_mm=1500.0,
        view_scale_status="ambiguous",
        view_assignment="ambiguous_local",
        unit_status="unresolved",
    )
    block = ev2b.classify_drift(IDENTITY, mutated, "1500", "1600")
    assert block["drift"] == ev2b.DRIFT_QUALIFICATION
    assert block["qualification_lost"] is True
    assert block["qualification_reasons"]
    assert block["view_scale_changed"] is True
    assert block["view_assignment_changed"] is True
    assert block["unit_changed"] is True


def test_plain_status_change_to_ambiguous_is_not_drift() -> None:
    mutated = dict(IDENTITY, status="ambiguous")
    block = ev2b.classify_drift(IDENTITY, mutated, "1500", "1600")
    assert block["drift"] == ev2b.DRIFT_NONE
    assert block["status_changed"] is True
    assert block["status_transition"] == "supported->ambiguous"


def test_drift_both_when_extent_and_qualification_move() -> None:
    mutated = _row(
        "a",
        low=0.0,
        high=51.0,
        line=100.0,
        printed=1600.0,
        span_mm=1500.0,
        unit_status="unresolved",
    )
    block = ev2b.classify_drift(IDENTITY, mutated, "1500", "1600")
    assert block["drift"] == ev2b.DRIFT_BOTH
    assert block["extent_shifted"] is True
    assert block["qualification_lost"] is True


def test_drift_uncomparable_when_a_row_is_missing() -> None:
    block = ev2b.classify_drift(None, IDENTITY, "1500", "1600")
    assert block["drift"] == ev2b.DRIFT_UNCOMPARABLE
    assert ev2b.classify_drift(IDENTITY, None, "1500", "1600")["drift"] == ev2b.DRIFT_UNCOMPARABLE


def test_text_length_flag_tracks_the_changed_token() -> None:
    block = ev2b.classify_drift(IDENTITY, dict(IDENTITY), "1500", "500")
    assert block["text_length_preserved"] is False


# --- magnitudes and the realised-delta guard ------------------------------


def test_magnitude_bucket_boundaries() -> None:
    assert ev2b.magnitude_bucket(0.01) == ev2b.MAGNITUDE_UNDER_2
    assert ev2b.magnitude_bucket(0.025) == ev2b.MAGNITUDE_2_3
    assert ev2b.magnitude_bucket(0.05) == ev2b.MAGNITUDE_3_10
    assert ev2b.magnitude_bucket(0.5) == ev2b.MAGNITUDE_10_100
    assert ev2b.magnitude_bucket(1.5) == ev2b.MAGNITUDE_GT_100


def test_shape_generators_land_in_their_buckets() -> None:
    for token in ("1500", "2400", "120", "300", "1000"):
        mid = ev2b.mid_candidate(token)
        high = ev2b.high_candidate(token)
        assert mid is not None and ev2b.magnitude_bucket(
            ev2b.realised_relative_delta(token, mid)
        ) == ev2b.MAGNITUDE_3_10, token
        assert high is not None and ev2b.magnitude_bucket(
            ev2b.realised_relative_delta(token, high)
        ) == ev2b.MAGNITUDE_10_100, token
    for token in ("1500", "2400", "120"):
        swap = ev2b.swap_candidate(token)
        assert swap is not None, token
        realised = ev2b.realised_relative_delta(token, swap)
        assert realised is not None and realised >= ev2b.MIN_SWAP_RELATIVE, token


def test_realised_delta_guard_accepts_every_planned_bucket() -> None:
    for token in ("1500", "2400", "120", "300", "1000"):
        for plan_class, builder in ev2b.SHAPE_BUILDERS.items():
            new_token = builder(token)
            if plan_class == "swap" and new_token is None:
                continue
            assert new_token is not None, (token, plan_class)
            realised = ev2b.realised_relative_delta(token, new_token)
            assert realised is not None
            plan = {
                "class_name": "chain_member",
                "old_text": token,
                "new_text": new_token,
                "relative_delta": round(float(realised), 6),
            }
            assert diagnose.plan_realised_delta_ok(plan) is True, (token, plan_class)
            if plan_class == "mid":
                assert ev2b.magnitude_bucket(realised) == ev2b.MAGNITUDE_3_10
            if plan_class == "high":
                assert ev2b.magnitude_bucket(realised) == ev2b.MAGNITUDE_10_100
            if plan_class == "swap":
                assert realised >= ev2b.MIN_SWAP_RELATIVE


# --- plan selection --------------------------------------------------------


def _target(index: int, family: str, options: dict[str, str]) -> ev2b.Target:
    return ev2b.Target(
        family=family,
        page_uid=f"page-{index}",
        annotation_key=f"key-{index}",
        rel_path="drawing.pdf",
        page_index=index,
        bbox=(1.0, 1.0, 2.0, 2.0),
        old_text="1500",
        token="1500",
        chain_key=f"chain-{index}",
        value_free=True,
        options=options,
    )


def test_select_plans_respects_aims_and_distinct_chains() -> None:
    targets = [
        _target(index, "set-a" if index % 2 else "set-b", {"mid": "1600", "high": "2500", "swap": "5100"})
        for index in range(12)
    ]
    plans, rejected = ev2b.select_plans(targets)
    assert len(plans) == 8
    assert rejected == []
    classes = [plan["plan_class"] for plan in plans]
    assert classes.count("mid") == 4
    assert classes.count("high") == 2
    assert classes.count("swap") == 2
    assert len({plan["relation_key"] for plan in plans}) == 8
    assert len({(plan["family"], plan["page_uid"]) for plan in plans}) == 8
    assert all(plan["relative_delta"] > ev2b.ADMISSION_TOLERANCE for plan in plans)


def test_select_plans_reports_a_shortfall_instead_of_substituting() -> None:
    targets = [_target(index, "set-a", {"mid": "1600"}) for index in range(3)]
    plans, rejected = ev2b.select_plans(targets)
    assert len(plans) == 3
    assert {plan["plan_class"] for plan in plans} == {"mid"}
    assert len(rejected) == 5
    assert all(item["reason"] == "no_target_left" for item in rejected)


# --- privacy ---------------------------------------------------------------


def test_privacy_scan_rejects_percentages_and_numeric_strings() -> None:
    scan = ev2b.published_privacy_scan(
        {
            "bucket": "3_10",
            "bad_numeric": "1500",
            "bad_percent": "6.7 %",
            "bad_mm": "1500 mm",
            "bad_file": "drawing.pdf",
        }
    )
    assert scan["numeric_only"] == 1
    assert scan["percent_figures"] == 1
    assert scan["dimension_like"] == 1
    assert scan["file_like"] == 1
    assert scan["suspicious"] == 4


def test_assembled_result_is_counts_only(tmp_path: Path) -> None:
    population_path = tmp_path / "population.json"
    population_path.write_text(
        json.dumps({"families": [], "totals": {"targetable_members": 0}}),
        encoding="utf-8",
    )
    planted_path = tmp_path / "planted.json"
    planted_path.write_text(
        json.dumps({"clean": 0, "signature_present": 0, "drift": {"none": 0}}),
        encoding="utf-8",
    )
    out_path = tmp_path / "results_2b.json"
    payload = ev2b.assemble(population_path, planted_path, 2, out_path)
    assert payload["privacy"]["suspicious"] == 0
    assert payload["locators"]["written"] == 2


def test_published_result_is_counts_only() -> None:
    published = Path(__file__).resolve().parents[1] / "results_2b.json"
    if not published.exists():
        return
    payload = json.loads(published.read_text(encoding="utf-8"))
    strings = ev2b.published_strings(payload)
    assert [text for text in strings if text.strip().lstrip("+-").replace(".", "", 1).isdigit()] == []
    assert [text for text in strings if "%" in text] == []
    assert payload["privacy"]["suspicious"] == 0


# --- population census over a synthetic database ---------------------------


def _database(tmp_path: Path) -> Path:
    data_root = tmp_path / "data"
    data_root.mkdir()
    conn = sqlite3.connect(data_root / "bim_review.sqlite3")
    conn.executescript(
        """
        CREATE TABLE runs (run_id TEXT, created_at TEXT);
        CREATE TABLE run_files (run_file_id INTEGER, rel_path TEXT);
        CREATE TABLE run_pages (page_uid TEXT, run_id TEXT, run_file_id INTEGER, page_index INTEGER);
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
    conn.execute("INSERT INTO run_files VALUES (1, 'drawing.pdf')")
    conn.execute("INSERT INTO run_pages VALUES ('p1', 'run', 1, 0)")
    for row in _chain_rows():
        conn.execute(
            "INSERT INTO dimension_annotations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                row["annotation_key"],
                "run",
                row["page_uid"],
                row["view_key"],
                row["orientation"],
                row["declared_scale_denominator"],
                row["printed_text"],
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


def test_population_counts_from_a_synthetic_database(tmp_path: Path) -> None:
    data_root = _database(tmp_path)
    inventory_path = tmp_path / "inventory.json"
    inventory_path.write_text(
        json.dumps(
            {
                "families": [
                    {
                        "family": "synthetic",
                        "indexed": True,
                        "data_root": str(data_root),
                        "pdf": {"native_pages": 1},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    payload = ev2b.population_counts(inventory_path)
    assert payload["totals"]["targetable_members"] == 2
    assert payload["totals"]["all_members_agree_chains"] == 1
    assert payload["totals"]["chains_with_targetable_member"] == 1
    assert payload["families"][0]["value_free_members"] == 2
    assert payload["families"][0]["shape_options"]["mid"] == 2
