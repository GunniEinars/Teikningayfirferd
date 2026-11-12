"""CONSTRUCTION REVIEW-30 — R-J6 cross-drawing storey-level consistency.

Every fixture is a real PyMuPDF drawing driven through the production
``extract -> index -> detect`` path.  The assertions read persisted findings and
rule evaluations, never hand-written rows.

The correspondence under test is the **ascending rank** of the explicit ``GK``
finished-floor levels, corroborated by all-but-one agreeing levels.  A changed
level is an advisory inquiry; an ambiguous set alignment is a refusal.
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz
import pytest

from bim_engine.config import Config
from bim_engine.detection import DetectionController
from bim_engine.level_consistency import (
    LEVEL_AGREEMENT_TOLERANCE_MM,
    LEVEL_CONSISTENCY_RULE_ID,
    LEVEL_CONSISTENCY_VERSION,
    LevelElevationConsistency,
    detect_level_consistency,
)
from bim_engine.rules import RULES_BY_ID
from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0


def _insert(page, x: float, baseline: float, text: str, size: float = 10.0) -> None:
    page.insert_text((float(x), float(baseline)), text, fontsize=float(size))


def _title(page, number: str, *, project: str = "23022", title: str = "UTLIT") -> None:
    tx, ty = 900.0, 600.0
    _insert(page, tx, ty, "Nr. teikningar:", 8.0)
    _insert(page, tx, ty + 14.0, number, 12.0)
    _insert(page, tx, ty + 34.0, "Tegund teikningar:", 8.0)
    _insert(page, tx, ty + 48.0, title, 12.0)
    _insert(page, tx + 200.0, ty + 34.0, "Mailikvardi@A1:", 8.0)
    _insert(page, tx + 200.0, ty + 48.0, "1:50", 12.0)
    _insert(page, tx + 200.0, ty + 70.0, "Verknúmer:", 8.0)
    _insert(page, tx + 200.0, ty + 84.0, project, 12.0)


def level_pdf(
    path: Path,
    *,
    number: str,
    levels: tuple[str, ...],
    project: str = "23022",
    title: str = "UTLIT",
) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 80.0, "GOLFKOTAR", 12.0)
    for index, value in enumerate(levels):
        _insert(page, 80.0, 160.0 + index * 44.0, f"GK +{value}", 11.0)
    _title(page, number, project=project, title=title)
    doc.save(str(path))
    doc.close()


def _run(tmp_path, pdfs: dict[str, dict]):
    return run_pdf_run(
        tmp_path,
        {name: (lambda path, spec=spec: level_pdf(path, **spec)) for name, spec in pdfs.items()},
    )


def _detect(db, cfg, run_id, *, rule_ids=None):
    return DetectionController(db, cfg).detect(run_id, rule_ids=rule_ids or [LEVEL_CONSISTENCY_RULE_ID])


def _r_j6_findings(db, run_id):
    return list(
        db.conn.execute(
            "SELECT * FROM findings WHERE run_id = ? AND rule_id = ? ORDER BY finding_id",
            (run_id, LEVEL_CONSISTENCY_RULE_ID),
        )
    )


def test_rule_is_registered_and_versioned():
    rule = RULES_BY_ID[LEVEL_CONSISTENCY_RULE_ID]
    assert isinstance(rule, LevelElevationConsistency)
    assert rule.rule_version == LEVEL_CONSISTENCY_VERSION
    assert rule.default_severity == "inquiry"


def test_matching_level_sets_complete_without_a_finding(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "13-02", "levels": ("34,05", "35,25", "40,27", "44,25")},
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 1
    assert result.inconsistent == 0
    assert result.comparisons[0].difference_mm == 0.0


def test_changed_level_is_one_advisory_inquiry(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-09", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "13-07", "levels": ("34,05", "35,25", "40,25", "44,25")},
        },
    )
    outcome = _detect(db, cfg, run_id)
    rows = _r_j6_findings(db, run_id)
    assert outcome.findings_created == 1
    assert len(rows) == 1
    row = rows[0]
    assert row["severity"] == "inquiry"
    assert row["category"] == "level_elevation_consistency"
    assert "40.270 m" in row["summary_is"]
    assert "40.250 m" in row["summary_is"]
    assert "20 mm" in row["summary_is"]
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 1
    assert result.inconsistent == 1
    assert abs(result.comparisons[0].difference_mm) == pytest.approx(20.0)
    assert result.comparisons[0].rank == 2


def test_single_differing_level_is_required(tmp_path):
    # Two differing levels are an ambiguous alignment, not two discrepancies.
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "13-02", "levels": ("34,05", "35,25", "40,20", "44,20")},
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 0
    assert result.refused["ambiguous_level_set_alignment"] >= 1


def test_different_level_counts_are_refused(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "13-02", "levels": ("34,05", "35,25", "44,25")},
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 0
    assert result.refused["level_set_count_mismatch"] >= 1


def test_fewer_than_three_levels_are_not_compared(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("35,25", "44,25")},
            "b.pdf": {"number": "13-02", "levels": ("35,25", "40,27")},
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 0
    assert result.refused["fewer_than_three_levels"] >= 1


def test_same_drawing_identifier_is_refused(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,25", "44,25")},
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 0
    assert result.refused["same_drawing_identifier"] >= 1


def test_different_series_are_not_compared(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "21-01", "levels": ("34,05", "35,25", "40,25", "44,25")},
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 0


def test_duplicate_printed_level_on_one_page_is_one_level(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {
                "number": "13-01",
                "levels": ("34,05", "35,25", "40,27", "44,25", "40,27", "34,05"),
            },
            "b.pdf": {"number": "13-02", "levels": ("34,05", "35,25", "40,27", "44,25")},
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 1
    assert len(result.page_sets[0].markers) == 4


def test_tolerance_is_documented_and_small(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            # 4 mm is inside the drafting tolerance, not a candidate.
            "b.pdf": {"number": "13-02", "levels": ("34,05", "35,25", "40,266", "44,25")},
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 1
    assert result.inconsistent == 0
    assert LEVEL_AGREEMENT_TOLERANCE_MM == 5.0


def test_cross_discipline_level_check_is_not_architectural_only(tmp_path):
    # A controlled production-path cross-discipline pair: one architectural
    # plan and one structural drawing in the same set/series. The rule has no
    # discipline filter, so the same rank-aligned GK comparison applies. This
    # demonstrates cross-discipline potential; it is not a real professional
    # cross-discipline drawing pair.
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "arch.pdf": {
                "number": "13-01",
                "title": "GRUNNMYND",
                "levels": ("34,05", "35,25", "40,27", "44,25"),
            },
            "struct.pdf": {
                "number": "13-02",
                "title": "BURDARMYND",
                "levels": ("34,05", "35,25", "40,25", "44,25"),
            },
        },
    )
    _detect(db, cfg, run_id)
    rows = _r_j6_findings(db, run_id)
    assert len(rows) == 1
    assert "40.270 m" in rows[0]["summary_is"]
    assert "40.250 m" in rows[0]["summary_is"]


def test_rule_evaluation_records_clean_and_not_applicable(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "13-02", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "c.pdf": {"number": "13-03", "levels": ("35,25", "44,25")},
        },
    )
    _detect(db, cfg, run_id)
    rows = list(
        db.conn.execute(
            "SELECT outcome, COUNT(*) AS n FROM rule_evaluations "
            "WHERE run_id = ? AND rule_id = ? GROUP BY outcome",
            (run_id, LEVEL_CONSISTENCY_RULE_ID),
        )
    )
    by_outcome = {row["outcome"]: int(row["n"]) for row in rows}
    assert by_outcome.get("evaluated_clean", 0) >= 2
    assert by_outcome.get("not_applicable", 0) >= 1
    assert by_outcome.get("candidate_detected", 0) == 0


# ---------------------------------------------------------------------------
# CR31: project authority, identity honesty and bounded subgroup recovery
# ---------------------------------------------------------------------------


def test_two_projects_with_the_same_series_are_never_compared(tmp_path):
    # A shared drawing-series number is not project authority.  These two pages
    # have one differing level and would previously have produced a finding.
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {
                "number": "13-01",
                "project": "21031",
                "levels": ("34,05", "35,25", "40,27", "44,25"),
            },
            "b.pdf": {
                "number": "13-02",
                "project": "31031",
                "levels": ("34,05", "35,25", "40,25", "44,25"),
            },
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 0
    assert result.refused["project_identity_mismatch"] >= 1
    assert result.refused.get("different_level_elevation", 0) == 0


def test_identical_levels_in_different_projects_are_not_correspondence(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {
                "number": "13-01",
                "project": "21031",
                "levels": ("34,05", "35,25", "40,27", "44,25"),
            },
            "b.pdf": {
                "number": "13-02",
                "project": "31031",
                "levels": ("34,05", "35,25", "40,27", "44,25"),
            },
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 0
    assert result.refused["project_identity_mismatch"] >= 1


def test_missing_project_authority_refuses_the_level_comparison(tmp_path):
    db, cfg, run_id, _ = run_pdf_run(
        tmp_path,
        {
            # A title block with no recognised project label: there is no
            # defensible project authority, so the comparison must fail closed.
            "a.pdf": lambda path: level_pdf(
                path,
                number="13-01",
                levels=("34,05", "35,25", "40,27", "44,25"),
                project="",
            ),
            "b.pdf": lambda path: level_pdf(
                path,
                number="13-02",
                levels=("34,05", "35,25", "40,25", "44,25"),
                project="",
            ),
        },
    )
    _detect(db, cfg, run_id)
    assert _r_j6_findings(db, run_id) == []
    result = detect_level_consistency(db, run_id)
    assert result.completed_checks == 0
    assert result.refused["project_identity_unresolved"] >= 1


def test_compatible_subgroup_recovers_pair_excluded_by_modal_reference(tmp_path):
    # Three pages share the modal 4-level signature; two more carry mutually
    # compatible signatures that each differ from the modal set in more than one
    # level.  The bounded signature-level subgroup pass recovers the pair, and
    # the recovered difference is still advisory.
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "13-02", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "c.pdf": {"number": "13-03", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "d.pdf": {"number": "13-04", "levels": ("34,05", "36,00", "41,00", "44,25")},
            "e.pdf": {"number": "13-05", "levels": ("34,05", "36,00", "41,00", "44,50")},
        },
    )
    _detect(db, cfg, run_id)
    result = detect_level_consistency(db, run_id)
    recovered = [item for item in result.comparisons if item.recovered_compatible_subgroup]
    assert len(recovered) == 1
    assert recovered[0].rank == 3
    assert abs(recovered[0].difference_mm) == pytest.approx(250.0)
    rows = _r_j6_findings(db, run_id)
    assert len(rows) == 1
    payload = json.loads(rows[0]["comparison_json"])
    assert payload["recovered_compatible_subgroup"] is True


def test_identity_is_never_presented_as_an_independent_storey(tmp_path):
    db, cfg, run_id, _ = _run(
        tmp_path,
        {
            "a.pdf": {"number": "13-01", "levels": ("34,05", "35,25", "40,27", "44,25")},
            "b.pdf": {"number": "13-02", "levels": ("34,05", "35,25", "40,25", "44,25")},
        },
    )
    _detect(db, cfg, run_id)
    rows = _r_j6_findings(db, run_id)
    assert len(rows) == 1
    payload = json.loads(rows[0]["comparison_json"])
    assert payload["independent_storey_identity"] is False
    assert payload["rank_correlated"] is True
    assert payload["correspondence_proven"] is False
    assert payload["identity_tier"] == "numerically_rank_correlated_level"
    assert payload["printed_value_order_used_for_rank"] is True
    assert payload["project_number"] == "23022"
    assert payload["project_authority"] == "native"
    assert "same storey" not in rows[0]["title_is"].casefold()
    assert "sömu hæðar" not in rows[0]["title_is"].casefold()


def _project_only_pdf(path: Path, *, number: str, project: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=W, height=H)
    _insert(page, 60.0, 80.0, "VERKNÚMER", 12.0)
    _title(page, number, project=project, title="GRUNNMYND")
    doc.save(str(path))
    doc.close()


def test_single_native_project_may_be_inherited_by_a_page_without_its_own(tmp_path):
    # The 13-series architectural sheets may omit the project field.  When the
    # whole run carries exactly one plausible native project number, that
    # project is defensible run-level authority.
    db, cfg, run_id, _ = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: level_pdf(
                path,
                number="13-01",
                levels=("34,05", "35,25", "44,25"),
                project="",
            ),
            "b.pdf": lambda path: level_pdf(
                path,
                number="13-02",
                levels=("34,05", "35,25", "44,25"),
                project="",
            ),
            "c.pdf": lambda path: _project_only_pdf(
                path, number="P01-0", project="23022"
            ),
        },
    )
    result = detect_level_consistency(db, run_id)
    assert len(result.page_sets) == 2
    assert {item.project_authority for item in result.page_sets} == {
        "single_native_project_in_run"
    }
    assert result.completed_checks == 1
    assert result.consistent == 1


def test_two_projects_prevent_run_level_inheritance(tmp_path):
    db, cfg, run_id, _ = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: level_pdf(
                path,
                number="13-01",
                levels=("34,05", "35,25", "44,25"),
                project="",
            ),
            "b.pdf": lambda path: level_pdf(
                path,
                number="13-02",
                levels=("34,05", "35,25", "44,25"),
                project="",
            ),
            "c.pdf": lambda path: _project_only_pdf(
                path, number="P01-0", project="21031"
            ),
            "d.pdf": lambda path: _project_only_pdf(
                path, number="P02-0", project="31031"
            ),
        },
    )
    result = detect_level_consistency(db, run_id)
    assert len(result.page_sets) == 0
    assert result.completed_checks == 0
    assert result.refused["project_identity_unresolved"] >= 1
