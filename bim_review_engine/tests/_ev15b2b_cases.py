"""Deterministic branch cases for EV-15B-2b (adaptive plan limitation text).

Each case calls the real producer on synthetic data and returns the Icelandic
texts it emits. The golden captured BEFORE the conversion proves that the
default locale reproduces them byte for byte. No real drawing, no installed
database and no network is used.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from types import SimpleNamespace

from bim_engine.adaptive_analysis import (
    PLAN_STATE_PLANNED,
    STRATEGY_MIXED,
    STRATEGY_NATIVE_DOCUMENTARY,
    STRATEGY_NATIVE_GEOMETRY,
    STRATEGY_RASTER_OCR,
    _plan_limitations,
    build_adaptive_plan,
    plan_limitations_for_contract,
    record_adaptive_plan,
)


def _tmp() -> Path:
    return Path(tempfile.mkdtemp(prefix="ev15b2b-"))


def _profile(
    *,
    strategy: str = STRATEGY_NATIVE_GEOMETRY,
    annotation_supported: int = 0,
    annotation_associated: int = 0,
    discipline: str | None = "structural",
    reference_count: int = 0,
    marker_count: int = 0,
) -> SimpleNamespace:
    """Only the attributes ``_plan_limitations`` reads (duck-typed profile)."""
    return SimpleNamespace(
        strategy=strategy,
        annotation_supported=annotation_supported,
        annotation_associated=annotation_associated,
        discipline=discipline,
        reference_count=reference_count,
        marker_count=marker_count,
    )


def _plan_limitation_case(kind: str) -> dict[str, str]:
    profiles = [_profile()]
    if kind == "none":
        pass
    elif kind == "raster":
        profiles = [
            _profile(strategy=STRATEGY_RASTER_OCR),
            _profile(strategy=STRATEGY_MIXED),
        ]
    elif kind == "unassociated":
        profiles = [
            _profile(annotation_supported=3, annotation_associated=1),
        ]
    elif kind == "unknown_discipline":
        profiles = [_profile(discipline=None), _profile(discipline="")]
    elif kind == "callouts":
        profiles = [_profile(reference_count=2, marker_count=1)]
    elif kind == "all":
        profiles = [
            _profile(strategy=STRATEGY_RASTER_OCR),
            _profile(
                strategy=STRATEGY_MIXED,
                annotation_supported=2,
                annotation_associated=1,
                discipline=None,
                reference_count=1,
                marker_count=2,
            ),
            _profile(strategy=STRATEGY_NATIVE_DOCUMENTARY),
        ]
    else:  # pragma: no cover - a mistyped case name is a test bug
        raise AssertionError(kind)
    lines = _plan_limitations(profiles)
    return {f"sentence_{i}": line for i, line in enumerate(lines)}


def _contract_plan(minimal: bool, stored: bool) -> dict:
    plan = {
        "selection": {
            "pages_total": 3,
            "strategies": {STRATEGY_MIXED: 2, STRATEGY_NATIVE_GEOMETRY: 1},
            "unsupported_checks": [] if minimal else ["R-C1", "R-G1"],
        },
        "outcome": None
        if minimal
        else {
            "duplicate_dimension": {
                "corroborated_groups": 2,
                "conflicting_groups": 1,
                "pages_applicable": 2,
            }
        },
        "limitations": (
            ["one explicit limitation", "second explicit limitation"]
            if stored
            else []
        ),
    }
    return plan


def _contract_plan_case(kind: str) -> dict[str, str]:
    if kind == "none":
        return {"line_0": str(plan_limitations_for_contract(None))}
    plan = _contract_plan(minimal=kind == "minimal", stored=kind == "stored")
    lines = plan_limitations_for_contract(plan)
    return {f"line_{i}": line for i, line in enumerate(lines)}


def _adaptive_contract_case(conflict: bool) -> dict[str, str]:
    """A real analysed run with a persisted adaptive plan (synthetic PDF)."""
    from bim_engine.review_contract import build_review_contract
    from tests._pdf_fixture import run_pdf_run
    from tests.test_duplicate_dimension import _sheet

    values = ("2000", "2100") if conflict else ("2000", "2000")
    root = _tmp()
    db, _cfg, run_id, _mapping = run_pdf_run(
        root,
        {
            "plan.pdf": lambda path: _sheet(
                path,
                number="EV15B2B-PLAN-01",
                values=values,
                second_y=30.0,
            )
        },
    )
    try:
        plan = build_adaptive_plan(db, run_id, engine_version="test")
        record_adaptive_plan(db, plan, state=PLAN_STATE_PLANNED)
        contract = build_review_contract(db, run_id)
        limitations = contract["analysis_coverage"]["limitations"]
        return {
            "plan_limitations": "\n".join(plan.limitations),
            "coverage_limitations": "\n".join(str(line) for line in limitations),
            "adaptive_limitations": "\n".join(
                str(line)
                for line in contract["adaptive_analysis"].get("limitations") or []
            ),
        }
    finally:
        db.close()


CASES = {
    "plan_limitations_none": lambda: _plan_limitation_case("none"),
    "plan_limitations_raster": lambda: _plan_limitation_case("raster"),
    "plan_limitations_unassociated": lambda: _plan_limitation_case(
        "unassociated"
    ),
    "plan_limitations_unknown_discipline": lambda: _plan_limitation_case(
        "unknown_discipline"
    ),
    "plan_limitations_callouts": lambda: _plan_limitation_case("callouts"),
    "plan_limitations_all": lambda: _plan_limitation_case("all"),
    "contract_plan_minimal": lambda: _contract_plan_case("minimal"),
    "contract_plan_stored": lambda: _contract_plan_case("stored"),
    "contract_plan_none": lambda: _contract_plan_case("none"),
    "adaptive_contract_conflict": lambda: _adaptive_contract_case(True),
    "adaptive_contract_clean": lambda: _adaptive_contract_case(False),
}

NAMES = list(CASES)


def run_case(name: str) -> dict[str, str]:
    return CASES[name]()
