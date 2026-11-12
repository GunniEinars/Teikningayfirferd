"""Synthetic **real PDF** fixtures for CORE-Q12 cross-page correspondence.

The grid evidence is always produced by writing real PDFs and running the
production extraction + indexing path, then the production CORE-Q10 classifier
and the CORE-Q12 correspondence projection. No classification or correspondence
result is injected into the projection.

Drawing identity and the independent page relationship are *controlled inputs*
for these rule tests: the synthetic title block is not always recognised by the
production identity layer, so the test seeds the persisted identity contract
that the production layer would write. The real 44-sheet run exercises the
production identity/relationship path end to end.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from bim_engine.index_store import stable_hash
from bim_engine.storage import Database
from tests._core_q10_fixture import MM_PER_PT, grid_sheet
from tests._pdf_fixture import run_pdf_run

W, H = 1191.0, 842.0
TOP_Y = 250.0
START_X = 150.0


def _axis(label: str, coord: float, edge: str = "top") -> dict[str, Any]:
    return {"label": str(label), "coord": float(coord), "edge": edge}


def top_grid(
    labels: Sequence[str],
    values: Sequence[float],
    *,
    start: float = START_X,
    mm_per_pt: float = MM_PER_PT,
    y: float = TOP_Y,
    reverse: bool = False,
) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, Any], ...]]:
    """Build a top-border axis chain and its printed dimension chain."""
    if len(values) + 1 != len(labels):
        raise ValueError("values must have one fewer item than labels")
    coordinates = [float(start)]
    for value in values:
        coordinates.append(coordinates[-1] + float(value) / float(mm_per_pt))
    if reverse:
        coordinates = [
            float(start) + (coordinates[-1] - coordinate) for coordinate in coordinates
        ]
    axes = tuple(_axis(label, coordinate) for label, coordinate in zip(labels, coordinates))
    dimensions = tuple(
        {
            "value": float(value),
            "endpoints": (float(coordinates[index]), float(coordinates[index + 1])),
            "y": float(y),
        }
        for index, value in enumerate(values)
    )
    return axes, dimensions


def _seed_identity(
    db: Database,
    run_id: str,
    page_uid: str,
    *,
    identifier: str,
    project_number: str = "77031",
    project_numbers: Sequence[str] | None = None,
    include_project_number: bool = True,
    discipline: str = "BURÐARVIRKI",
    text_evidence_origin: str = "native",
    titleblock_evidence_origin: str | None = None,
    ocr_only_titleblock_identity: bool | None = None,
    agreement: str = "agree",
    field_origins: Mapping[str, str] | None = None,
    ambiguity: str | None = None,
) -> None:
    origins = (
        dict(field_origins)
        if field_origins is not None
        else {
            "project_number": "native",
            "project": "native",
            "discipline": "native",
            "drawing_number": "native",
        }
    )
    evidence = {
        "text_evidence_origin": text_evidence_origin,
        "titleblock_evidence_origin": (
            titleblock_evidence_origin or text_evidence_origin
        ),
        "titleblock_field_origins": origins,
        "ambiguity": ambiguity,
        "ocr_only_titleblock_identity": (
            text_evidence_origin == "ocr"
            if ocr_only_titleblock_identity is None
            else bool(ocr_only_titleblock_identity)
        ),
    }
    identity_key = stable_hash("q12-identity", run_id, page_uid, identifier)
    now = datetime.now(timezone.utc).isoformat()
    # The fixture replaces the production identity contract for this page with
    # a controlled one. The production schema replaces/updates the row; leaving
    # both rows would correctly be treated as a conflicting-identity ambiguity.
    db.conn.execute(
        "DELETE FROM titleblock_fields WHERE run_id=? AND page_uid=?",
        (run_id, page_uid),
    )
    db.conn.execute(
        "DELETE FROM drawing_identities WHERE run_id=? AND page_uid=?",
        (run_id, page_uid),
    )
    cursor = db.conn.execute(
        "INSERT INTO drawing_identities ("
        "run_id, page_uid, identity_key, full_identifier, normalized_identifier, "
        "filename_identifier, titleblock_identifier, identifier_source, agreement, "
        "drawing_title, drawing_type, drawing_category, discipline, revision_issue, "
        "scale, confidence, evidence_json, method, rule_version, created_at"
        ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            run_id,
            page_uid,
            identity_key,
            identifier,
            identifier,
            identifier,
            identifier,
            "titleblock",
            agreement,
            "Grunnmynd",
            "Grunnmynd",
            "Grunnmynd",
            discipline,
            "A",
            "1:100",
            1.0,
            __import__("json").dumps(evidence),
            "titleblock_spatial_pattern",
            "q12-test",
            now,
        ),
    )
    identity_id = int(cursor.lastrowid)
    project_rows: Sequence[str] = (
        tuple(project_numbers)
        if project_numbers is not None
        else ((project_number,) if include_project_number else ())
    )
    fields: list[tuple[str, str]] = [
        (key, value) for key, value in (("project_number", value) for value in project_rows)
    ]
    fields.extend(
        [
            ("project", "Q12 synthetic project"),
            ("discipline", discipline),
        ]
    )
    for field_key, field_value in fields:
        db.conn.execute(
            "INSERT INTO titleblock_fields ("
            "run_id, page_uid, identity_id, field_key, field_value, label_text, "
            "method, confidence, field_key_hash"
            ") VALUES (?,?,?,?,?,?,?,?,?)",
            (
                run_id,
                page_uid,
                identity_id,
                field_key,
                field_value,
                field_key,
                "titleblock_spatial_pattern",
                1.0,
                stable_hash("q12-field", run_id, page_uid, field_key, field_value),
            ),
        )
    db.conn.commit()


def add_identity_row(
    db: Database,
    run_id: str,
    page_uid: str,
    *,
    identifier: str,
    agreement: str = "disagree",
) -> None:
    """Add a second persisted drawing-identity row for one page.

    The schema does not forbid this; CORE-Q12R must fail closed rather than
    silently choose the last row.
    """
    now = datetime.now(timezone.utc).isoformat()
    db.conn.execute(
        "INSERT INTO drawing_identities ("
        "run_id, page_uid, identity_key, full_identifier, normalized_identifier, "
        "filename_identifier, titleblock_identifier, identifier_source, agreement, "
        "drawing_title, drawing_type, drawing_category, discipline, revision_issue, "
        "scale, confidence, evidence_json, method, rule_version, created_at"
        ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            run_id,
            page_uid,
            stable_hash("q12-identity-extra", run_id, page_uid, identifier),
            identifier,
            identifier,
            identifier,
            identifier,
            "titleblock",
            agreement,
            "Grunnmynd",
            "Grunnmynd",
            "Grunnmynd",
            "BURÐARVIRKI",
            "A",
            "1:100",
            1.0,
            __import__("json").dumps(
                {
                    "text_evidence_origin": "native",
                    "titleblock_evidence_origin": "native",
                    "titleblock_field_origins": {
                        "project_number": "native",
                        "project": "native",
                        "discipline": "native",
                        "drawing_number": "native",
                    },
                    "ambiguity": None,
                    "ocr_only_titleblock_identity": False,
                }
            ),
            "titleblock_spatial_pattern",
            "q12-test",
            now,
        ),
    )
    db.conn.commit()


def relationship(
    *,
    project: str = "77031",
    discipline: str = "BURÐARVIRKI",
    targets: Sequence[str] = ("section-target",),
    identifiers: Sequence[str] = ("SECTION-1",),
) -> dict[str, Any]:
    return {
        "bases": ["shared_section_reference_context"],
        "shared_target_page_uids": list(targets),
        "shared_target_identifiers": list(identifiers),
        "project_values": [project],
        "discipline_values": [discipline],
        "comparison_count": 1,
        "details": [
            {
                "source": "test_shared_context",
                "edge_basis": "shared_section_reference_context",
                "shared_context_basis": "same_section_or_detail_reference",
            }
        ],
        "graph_error": None,
    }


def run_pair(
    tmp_path,
    left: Mapping[str, Any],
    right: Mapping[str, Any],
    *,
    page_relationships: Mapping[frozenset[str], Mapping[str, Any]] | None = None,
    expected_source_sha256: Mapping[str, str] | None = None,
    page_pairs: Iterable[Sequence[str]] | None = None,
    seed_identities: bool = True,
    stale_source_name: str | None = None,
    correspondence_mode: str | None = None,
):
    """Write two real PDFs, run the production path and the projection."""
    from bim_engine.grid_correspondence import build_grid_correspondence

    specs = [left, right]
    pdfs = {}
    for spec in specs:
        pdfs[str(spec["name"])] = (
            lambda path, spec=spec: grid_sheet(
                path,
                axes=tuple(spec.get("axes") or ()),
                dimension=(spec.get("dimensions") or (None,))[0],
                extra_dimensions=tuple((spec.get("dimensions") or ())[1:]),
                extra_lines=tuple(spec.get("extra_lines") or ()),
                rotation=int(spec.get("rotation") or 0),
                scale_label=str(spec.get("scale_label") or "1:100"),
                scale_mismatch_ratio=float(spec.get("scale_mismatch_ratio") or 1.0),
                number=str(spec.get("number") or spec["name"]),
                project=str(spec.get("project") or "77031"),
                mm_per_pt=float(spec.get("mm_per_pt") or MM_PER_PT),
            )
        )
    db, _cfg, run_id, mapping = run_pdf_run(tmp_path, pdfs)
    if seed_identities:
        for spec in specs:
            agreement = str(spec.get("identity_agreement") or "agree")
            # A real persisted filename-only producer state has no title-block
            # evidence at all: agreement=filename_only, titleblock origin=none,
            # no per-field title-block origins. A caller that explicitly supplies
            # a title-block origin is deliberately constructing the contradictory
            # synthetic state used by the adversarial inconsistent-contract test.
            real_filename_only = (
                agreement == "filename_only"
                and "titleblock_evidence_origin" not in spec
                and "field_origins" not in spec
            )
            titleblock_origin = spec.get("titleblock_evidence_origin")
            if real_filename_only:
                titleblock_origin = "none"
            field_origins = spec.get("field_origins")
            if real_filename_only:
                field_origins = {}
            _seed_identity(
                db,
                run_id,
                mapping[str(spec["name"])],
                identifier=str(spec.get("number") or spec["name"]),
                project_number=str(spec.get("project_number") or "77031"),
                project_numbers=spec.get("project_numbers"),
                include_project_number=bool(
                    spec.get("include_project_number", True)
                ),
                discipline=(
                    str(spec["discipline"])
                    if "discipline" in spec
                    else "BURÐARVIRKI"
                ),
                text_evidence_origin=str(
                    spec.get("text_evidence_origin") or "native"
                ),
                titleblock_evidence_origin=titleblock_origin,
                ocr_only_titleblock_identity=spec.get(
                    "ocr_only_titleblock_identity"
                ),
                agreement=agreement,
                field_origins=field_origins,
                ambiguity=spec.get("identity_ambiguity"),
            )
    if page_relationships is None:
        relationships = {
            frozenset((mapping[str(left["name"])], mapping[str(right["name"])])): relationship()
        }
    else:
        relationships = dict(page_relationships)
    pairs = page_pairs
    if pairs is None:
        pairs = [(mapping[str(left["name"])], mapping[str(right["name"])])]
    expected = (
        dict(expected_source_sha256) if expected_source_sha256 is not None else None
    )
    if stale_source_name is not None:
        expected = dict(expected or {})
        expected[mapping[str(stale_source_name)]] = "0" * 64
    projection = build_grid_correspondence(
        db,
        run_id,
        page_pairs=pairs,
        page_relationships=relationships,
        expected_source_sha256=expected,
        **(
            {"correspondence_mode": correspondence_mode}
            if correspondence_mode is not None
            else {}
        ),
    )
    return db, run_id, mapping, projection


def system_records(projection: Mapping[str, Any]) -> list[dict[str, Any]]:
    return list(projection.get("systems") or ())


def only_system(projection: Mapping[str, Any]) -> dict[str, Any]:
    records = system_records(projection)
    assert len(records) == 1, [record.get("classification") for record in records]
    return records[0]


__all__ = [
    "W",
    "H",
    "TOP_Y",
    "START_X",
    "MM_PER_PT",
    "_seed_identity",
    "add_identity_row",
    "top_grid",
    "relationship",
    "run_pair",
    "system_records",
    "only_system",
]
