"""Build the sanitized GENERALIZATION-4H drafter qualification package.

Reads an isolated run read-only and emits six representative reviewer cases.
No client drawing number, project identifier, file name, path or drawing
content is written; link/annotation keys are short hashes. Every human
judgement field is emitted as null and the package is explicitly pending.

Usage:
    python snapshots/generalization_4h/tools/build_qualification_package.py \
        --db <isolated bim_review.sqlite3> \
        --out snapshots/generalization_4h/data/drafter-qualification-package.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "bim_review_engine"))

from bim_engine.index_store import IndexStore  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.view_references import build_view_reference_graph  # noqa: E402


def _labels(db: Database, run_id: str) -> dict[str, str]:
    rows = db.conn.execute(
        "SELECT rp.page_uid FROM run_pages rp "
        "JOIN run_files rf ON rf.run_file_id = rp.run_file_id "
        "WHERE rp.run_id = ? ORDER BY rf.run_file_id, rp.page_index",
        (run_id,),
    )
    return {row[0]: f"SHEET-{rank:03d}" for rank, row in enumerate(rows, 1)}


def _short(value: object) -> str | None:
    text = str(value or "")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12] if text else None


def _bbox(value: object) -> list[float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    try:
        return [round(float(item), 2) for item in value]
    except (TypeError, ValueError):
        return None


def _review_fields() -> dict:
    return {
        "decision": None,
        "relationship_valid": None,
        "same_engineering_subject": None,
        "same_physical_component": None,
        "property_evidence_sufficient": None,
        "rationale_is": None,
        "reviewer_confidence": None,
        "reviewer_role": None,
        "reviewed_at": None,
    }


def _link_case(link, labels: dict[str, str]) -> dict:
    payload = link.to_dict()
    source_view = payload.get("source_view") or {}
    target_resolution = payload.get("target_view_resolution") or {}
    target_view = target_resolution.get("target_view") or {}
    source_subjects = []
    for subject in payload.get("source_subjects") or ():
        if not isinstance(subject, dict):
            continue
        source_subjects.append(
            {
                "element_identifier": subject.get("element_identifier"),
                "property_name": subject.get("property_name"),
                "direction": subject.get("direction"),
                "value": subject.get("value"),
                "unit": subject.get("unit"),
                "evidence_bbox": _bbox(subject.get("evidence_bbox")),
                "annotation_key": _short(subject.get("annotation_key")),
            }
        )
    return {
        "source": {
            "sheet": labels.get(link.source_page_uid),
            "view_heading": source_view.get("heading"),
            "view_key": _short(source_view.get("view_key")),
            "evidence_bbox": _bbox(payload.get("evidence_bbox")),
            "marker_bbox": _bbox(payload.get("marker_bbox")),
        },
        "target": {
            "sheet": labels.get(link.target_page_uid),
            "view_heading": target_view.get("heading"),
            "view_key": _short(target_view.get("view_key")),
        },
        "printed_marker_label": link.printed_marker_label,
        "page_resolution_status": link.page_resolution_status,
        "target_view_status": link.target_view_resolution.status,
        "relationship_status": link.relationship_status,
        "relationship_basis": link.relationship_basis,
        "relationship_refusal_reason": link.relationship_refusal_reason,
        "revision_relationship": link.revision_relationship,
        "revision_difference_accepted": link.revision_difference_accepted,
        "source_revision": link.source_revision,
        "target_revision": link.target_revision,
        "reciprocal_page_reference": link.reciprocal_page_reference,
        "comparison_status": link.comparison_status,
        "comparison_admitted": bool(payload.get("comparison_admitted")),
        "comparison_record_written": bool(payload.get("comparison_record_written")),
        "native_subject_status": getattr(link, "native_subject_status", None),
        "subject_link_status": getattr(link, "subject_link_status", None),
        "stage_f_status": getattr(link, "stage_f_status", None),
        "stage_f_scope": getattr(link, "stage_f_scope", None),
        "source_pointer_status": getattr(link, "source_pointer_status", None),
        "source_pointer_region_bbox": _bbox(
            getattr(link, "source_pointer_region_bbox", None)
        ),
        "source_subjects": source_subjects,
        "target_subjects": [],
    }


def _comparison_case(record: dict, labels: dict[str, str]) -> dict:
    payload = record
    source = payload.get("source") or {}
    target = payload.get("target") or {}
    source_geometry = source.get("evidence_geometry") or {}
    target_geometry = target.get("evidence_geometry") or {}
    relationship = payload.get("relationship") or {}
    return {
        "source": {
            "sheet": labels.get(payload.get("source_page_uid")),
            "view_key": _short(source_geometry.get("view_key")),
            "evidence_bbox": _bbox(source_geometry.get("text_bbox")),
            "mark_bbox": _bbox(source_geometry.get("mark_bbox")),
            "annotation_key": _short(source_geometry.get("annotation_key")),
        },
        "target": {
            "sheet": labels.get(payload.get("target_page_uid")),
            "view_key": _short(target_geometry.get("view_key")),
            "evidence_bbox": _bbox(target_geometry.get("text_bbox")),
            "mark_bbox": _bbox(target_geometry.get("mark_bbox")),
            "annotation_key": _short(target_geometry.get("annotation_key")),
        },
        "element_identifier": payload.get("element_identifier"),
        "property_name": payload.get("property_name"),
        "direction": payload.get("direction"),
        "scope": payload.get("scope"),
        "source_value": source.get("value"),
        "target_value": target.get("value"),
        "source_unit": source.get("unit"),
        "target_unit": target.get("unit"),
        "source_scale": source_geometry.get("declared_scale"),
        "target_scale": target_geometry.get("declared_scale"),
        "comparison_state": payload.get("comparison_state"),
        "provenance_class": payload.get("provenance_class"),
        "evidence_authority": payload.get("evidence_authority"),
        "correspondence_basis": payload.get("correspondence_basis"),
        "relationship": {
            "edge_basis": relationship.get("edge_basis"),
            "revision_basis": relationship.get("revision_basis"),
            "shared_context_basis": relationship.get("shared_context_basis"),
            "shared_target_identifier_count": len(
                relationship.get("shared_target_identifiers") or []
            ),
        },
    }


def build(db_path: str) -> dict:
    db = Database(db_path)
    try:
        run_id = db.conn.execute("SELECT run_id FROM runs").fetchone()[0]
        labels = _labels(db, run_id)
        projection = build_view_reference_graph(db, IndexStore(db), run_id)
        admitted = [link for link in projection.links if link.admitted]
        refused = [
            link
            for link in projection.links
            if link.relationship_status == "refused"
        ]
        unresolved = [
            link
            for link in projection.links
            if link.relationship_status == "unresolved"
            and link.page_resolution_status == "resolved_unique"
            and link.target_view_resolution.status == "unresolved"
        ]
        comparison_rows = [
            json.loads(row[0] or "{}")
            for row in db.conn.execute(
                "SELECT deterministic_json FROM visual_comparisons "
                "WHERE run_id = ? ORDER BY comparison_id",
                (run_id,),
            )
        ]
        stage_e = []
        for row in db.conn.execute(
            "SELECT page_uid, identity_scope, property_name, evidence_json, "
            "annotation_key FROM dimension_annotations WHERE run_id = ?",
            (run_id,),
        ):
            evidence = json.loads(row["evidence_json"] or "{}")
            geometric = evidence.get("geometric_subject") or {}
            if str(geometric.get("stage") or "").upper() != "E":
                continue
            semantic = geometric.get("semantic_subject") or {}
            stage_e.append(
                {
                    "sheet": labels.get(row["page_uid"]),
                    "identity_scope": row["identity_scope"],
                    "property_name": row["property_name"],
                    "annotation_key": _short(row["annotation_key"]),
                    "type_label": semantic.get("type_label"),
                    "component_instance_key": _short(
                        semantic.get("component_instance_key")
                    ),
                    "component_identity": semantic.get("identifier"),
                    "direction": semantic.get("direction"),
                    "value_independent": semantic.get("value_independent"),
                    "cross_view_correspondence": geometric.get(
                        "cross_view_correspondence"
                    ),
                    "evidence_bbox": _bbox(evidence.get("text_bbox")),
                }
            )
        source_hashes = []
        for row in db.conn.execute(
            "SELECT evidence_json FROM drawing_identities WHERE run_id = ?", (run_id,)
        ):
            evidence = json.loads(row[0] or "{}")
            if evidence.get("source_sha256"):
                source_hashes.append(str(evidence["source_sha256"]))
    finally:
        db.close()

    plan_detail = next(
        (
            link
            for link in admitted
            if link.source_view
            and "1. H" in (link.source_view.heading or "").upper()
            and link.target_view_resolution.target_view
            and "1 SNI" in (link.target_view_resolution.target_view.heading or "").upper()
            and link.target_page_uid != link.source_page_uid
        ),
        admitted[0],
    )
    component_mark = next(
        (
            payload
            for payload in comparison_rows
            if str(payload.get("element_identifier") or "").startswith("TYPELEVEL:U")
        ),
        comparison_rows[0],
    )
    grid_member = next(
        (
            payload
            for payload in comparison_rows
            if "HEB" in str(payload.get("element_identifier") or "")
        ),
        comparison_rows[0],
    )
    type_level = next(
        (
            payload
            for payload in comparison_rows
            if "U2" in str(payload.get("element_identifier") or "")
        ),
        component_mark,
    )
    # The stage-E page is known only from the local run; match by sheet label.
    stage_e_sheet = stage_e[0]["sheet"] if stage_e else None
    region_link = next(
        (
            link
            for link in admitted
            if labels.get(link.source_page_uid) == stage_e_sheet
            and link.target_view_resolution.target_view
        ),
        plan_detail,
    )
    rejected = unresolved[0] if unresolved else (refused[0] if refused else plan_detail)

    cases = [
        {
            "case_id": "G4H-Q1",
            "kind": "plan_detail_navigation",
            "title_is": "Grunnmynd → deiliteikning: er leiðsögnin rétt?",
            "engineering_question_is": (
                "Vísar prentaða kallið á upprunateikningunni í þá deilisýn sem "
                "kerfið fann, og er hún rétt frátekin sem leiðsögn (ekki sem staðfest "
                "einingatengsl)?"
            ),
            "engine_status": _link_case(plan_detail, labels),
            "missing_evidence": [
                "staðfesting þess að kallið vísi í þessa tilteknu deilisýn",
                "staðfesting á því að sama eining eða eiginleiki sé í báðum sýnum",
            ],
            "reviewer": _review_fields(),
        },
        {
            "case_id": "G4H-Q2",
            "kind": "unique_component_mark",
            "title_is": "Prentað einingarmerki og mál innan sýnar",
            "engineering_question_is": (
                "Er mál sem kerfið tengdi prentuðu merkingu í raun mál þeirrar "
                "einingar sem merkið tilgreinir, og er umferð merkisins einsýn?"
            ),
            "engine_status": _comparison_case(component_mark, labels),
            "missing_evidence": [
                "staðfesting á að merki og mál tilheyri sömu einingu",
                "staðfesting á að ekkert annað merki eða mál eig i hlut",
            ],
            "reviewer": _review_fields(),
        },
        {
            "case_id": "G4H-Q3",
            "kind": "grid_qualified_structural_member",
            "title_is": "Grid-tengd burðarvirki: HEB160 þverskurðarmál",
            "engineering_question_is": (
                "Er HEB160 þverskurðarmálið 190 mm á báðum teikningum mælt á sama "
                "hátt og með sama forskrift, og er það aðeins gerðarstigsjafnað en "
                "ekki fullyrðing um sama steypta/byggða einstakling?"
            ),
            "engine_status": _comparison_case(grid_member, labels),
            "missing_evidence": [
                "staðfesting á að sama forskrift (HEB160) eigi við báðar mælingar",
                "staðfesting á að mælingin sé þverskurðarmál en ekki önnur vídd",
                "staðfesting á að jafna megi án þess að fullyrða sama einstakling",
            ],
            "reviewer": _review_fields(),
        },
        {
            "case_id": "G4H-Q4",
            "kind": "region_assembly_callout",
            "title_is": "Svæðis-/samsetningarkall: stig E eining án staðfestrar "
            "millisýnar-tengingar",
            "engineering_question_is": (
                "Er hægt að sýna fram á að einingin í upprunasýninni (UPN-forskrift "
                "með leiddri vídd) sé sama eining og í markvísun, eða á að halda "
                "tengingunni óstaðfestri?"
            ),
            "engine_status": {
                "stage_e_subject": stage_e[0] if stage_e else None,
                "navigation_candidate": _link_case(region_link, labels),
            },
            "missing_evidence": [
                "staðfest, prentuð millisýnar-tilvísun sem tengir sýnirnar",
                "annað sjálfstætt, gildisóháð sama-einingar-viðfang í markvísun",
                "samræmd eiginleika- og stefnugögn og staðbundin mælikvarðaheimild",
            ],
            "reviewer": _review_fields(),
        },
        {
            "case_id": "G4H-Q5",
            "kind": "type_level_not_physical_instance",
            "title_is": "Gerðarstigsjöfnuð U2-mál: má ekki túlka sem sama einstakling",
            "engineering_question_is": (
                "Styðja gögnin aðeins að sami skilgreindi púðagerð (U2) hafi sama "
                "mál 1500 mm á báðum teikningum, en ekki að um sama líkamlega púða "
                "sé að ræða?"
            ),
            "engine_status": _comparison_case(type_level, labels),
            "missing_evidence": [
                "staðfesting á að um sama líkamlega einingu sé að ræða (kerfið "
                "fullyrðir það ekki)",
                "staðfesting á staðsetningu og auðkenni einstaklings",
            ],
            "reviewer": _review_fields(),
        },
        {
            "case_id": "G4H-Q6",
            "kind": "rejected_or_ambiguous_candidate",
            "title_is": "Hafnað/óleyst tilvísan: á að leyfa leiðsögnina?",
            "engineering_question_is": (
                "Er prentaða kallið í raun tilvísun í markteikninguna þótt kerfið "
                "hafi ekki getað tengt það einræðri sýn, og hvaða sjálfstæða sönnun "
                "þyrfti til að leyfa hana?"
            ),
            "engine_status": _link_case(rejected, labels),
            "missing_evidence": [
                "einsýn prentuð sýnarmerking á markteikningu",
                "staðfesting á að kallið tilheyri skýrri upprunasýn",
            ],
            "reviewer": _review_fields(),
        },
    ]
    return {
        "scope": "GENERALIZATION-4H drafter qualification package",
        "sanitization": (
            "SHEET-NNN labels, view headings, printed marks, values, units, scales, "
            "bounding boxes and short hashes only. No drawing number, title, file "
            "name, path, project identifier or drawing image is included."
        ),
        "source_set": {
            "pages": len(source_hashes),
            "combined_source_sha256": hashlib.sha256(
                "".join(sorted(source_hashes)).encode("utf-8")
            ).hexdigest(),
        },
        "human_qualification": {
            "status": "pending",
            "decisions_received": 0,
            "note": (
                "No human reviewer decision is recorded in this package. The engine "
                "does not prefill or infer a human judgement. A reviewer must open "
                "the authorized local drawings, answer each case independently and "
                "fill the reviewer block."
            ),
        },
        "cases": cases,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    payload = build(args.db)
    Path(args.out).write_text(
        json.dumps(payload, indent=1, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "cases": len(payload["cases"]),
                "human_qualification": payload["human_qualification"]["status"],
                "source_set": payload["source_set"],
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
