"""Regenerate the CORE-Q12R/R2 production-path blocker reproduction record.

The record is produced by writing real PDFs and running the production
extraction/indexing/classification/correspondence path. No classification or
correspondence result is injected.

Usage:
    python snapshots/core_q12/tools/build_blocker_reproduction.py \
        --out snapshots/core_q12/data/q12r-blocker-reproduction.json
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ENGINE_ROOT = ROOT / "bim_review_engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests._core_q12_fixture import (  # noqa: E402
    MM_PER_PT,
    only_system,
    relationship,
    run_pair,
    top_grid,
)

LABELS = ("A8", "A9", "A10", "A11", "A12")
VALUES = (7380.0, 5820.0, 7400.0, 7580.0)


def _spec(name: str, **kwargs) -> dict:
    axes, dimensions = top_grid(
        LABELS,
        VALUES,
        start=float(kwargs.pop("start", 150.0)),
        mm_per_pt=float(kwargs.pop("mm_per_pt", MM_PER_PT)),
        reverse=bool(kwargs.pop("reverse", False)),
    )
    spec = {
        "name": name,
        "axes": axes,
        "dimensions": dimensions,
        "number": f"T-{name}",
    }
    spec.update(kwargs)
    return spec


def _summary(record: dict) -> dict:
    return {
        "classification": record["classification"],
        "conflicts": list(record.get("conflicts") or ()),
        "refusal_reasons": list(record.get("refusal_reasons") or ()),
        "limitations": list(record.get("limitations") or ()),
    }


def _run_case(name: str, left: dict, right: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="q12r2-case-") as directory:
        db, _run_id, _mapping, projection = run_pair(
            Path(directory), left, right
        )
        try:
            record = only_system(projection)
            return {"case": name, **_summary(record)}
        finally:
            db.close()


def _run_relationship_case(
    name: str, left: dict, right: dict, page_relationship: dict
) -> dict:
    from bim_engine.grid_correspondence import build_grid_correspondence

    with tempfile.TemporaryDirectory(prefix="q12r2-case-") as directory:
        db, run_id, mapping, _projection = run_pair(
            Path(directory), left, right, page_relationships={}
        )
        try:
            pair = frozenset(
                (mapping[str(left["name"])], mapping[str(right["name"])])
            )
            projection = build_grid_correspondence(
                db,
                run_id,
                page_pairs=[(mapping[str(left["name"])], mapping[str(right["name"])])],
                page_relationships={pair: page_relationship},
            )
            record = only_system(projection)
            return {"case": name, **_summary(record)}
        finally:
            db.close()


def build() -> dict:
    cases = [
        _run_case(
            "fused_text_origin",
            _spec("a.pdf", text_evidence_origin="fused"),
            _spec("b.pdf"),
        ),
        _run_case(
            "ocr_project_number_native_name",
            _spec(
                "a.pdf",
                field_origins={
                    "project_number": "ocr",
                    "project": "native",
                    "discipline": "native",
                    "drawing_number": "native",
                },
            ),
            _spec("b.pdf"),
        ),
        _run_case(
            "fused_project_number_native_name",
            _spec(
                "a.pdf",
                field_origins={
                    "project_number": "fused",
                    "project": "native",
                    "discipline": "native",
                    "drawing_number": "native",
                },
            ),
            _spec("b.pdf"),
        ),
        _run_case(
            "ocr_drawing_number",
            _spec(
                "a.pdf",
                field_origins={
                    "project_number": "native",
                    "project": "native",
                    "discipline": "native",
                    "drawing_number": "ocr",
                },
            ),
            _spec("b.pdf"),
        ),
        _run_case(
            "ocr_only_titleblock_identity",
            _spec("a.pdf", ocr_only_titleblock_identity=True),
            _spec("b.pdf"),
        ),
        _run_case(
            "filename_only_real_producer_state",
            _spec("a.pdf", identity_agreement="filename_only"),
            _spec("b.pdf"),
        ),
        _run_case(
            "filename_only_contradictory_native_titleblock",
            _spec(
                "a.pdf",
                identity_agreement="filename_only",
                titleblock_evidence_origin="native",
                field_origins={
                    "project_number": "native",
                    "project": "native",
                    "discipline": "native",
                    "drawing_number": "native",
                },
            ),
            _spec("b.pdf"),
        ),
        _run_case(
            "missing_project_number",
            _spec("a.pdf", include_project_number=False),
            _spec("b.pdf"),
        ),
        _run_case(
            "conflicting_project_numbers",
            _spec("a.pdf", project_numbers=("77031", "88031")),
            _spec("b.pdf"),
        ),
        _run_relationship_case(
            "shared_section_basis_without_targets",
            _spec("a.pdf"),
            _spec("b.pdf"),
            relationship(targets=()),
        ),
        _run_relationship_case(
            "shared_section_basis_without_identifiers",
            _spec("a.pdf"),
            _spec("b.pdf"),
            relationship(identifiers=()),
        ),
        _run_case(
            "placeholder_discipline",
            _spec("a.pdf", discipline="N/A"),
            _spec("b.pdf"),
        ),
        _run_case(
            "placeholder_printed_identifier",
            _spec("a.pdf", number="---"),
            _spec("b.pdf"),
        ),
        _run_case(
            "valid_native_control",
            _spec("a.pdf"),
            _spec("b.pdf"),
        ),
    ]
    return {
        "scope": (
            "CORE-Q12R/R2 production-path reproduction of the reviewed "
            "counterexamples and valid native control"
        ),
        "generator": "snapshots/core_q12/tools/build_blocker_reproduction.py",
        "cases": cases,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    payload = build()
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({"cases": len(payload["cases"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
