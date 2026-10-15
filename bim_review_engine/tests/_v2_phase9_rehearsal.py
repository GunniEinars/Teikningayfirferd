"""Gate-0 W4 - offline end-to-end rehearsal of the sanctioned V2 live path."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import fitz

from bim_engine.drawing_model import build_collection_model
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    authorize_synthetic_data_dir,
    pilot_content_fingerprint,
    require_dev,
)
from bim_engine.v2_evidence_materialization import materialized_visual_run_id
from bim_engine.v2_live_pilot import (
    LivePilotAuthorization,
    LivePilotSession,
    run_live_pilot,
)
from bim_engine.v2_localized_inspection import LOCALIZED_RENDER_KIND
from bim_engine.vision import PROVIDER_SCRIPTED, VisionConfig
from tests._v2_phase9_qualification import build_qualification_collection
from tests._v2_pilot_fixture import source_pdf_sha256

PAGE_W, PAGE_H = 1191.0, 842.0
MAX_REQUESTS = 30


def _vision_config() -> VisionConfig:
    return VisionConfig(provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=True)


def _session(provider, auth) -> LivePilotSession:
    return LivePilotSession(provider=provider, vision_config=_vision_config(), authorization=auth)


def _obs_rows(db, run_id):
    vrid = materialized_visual_run_id(run_id)
    return db.conn.execute(
        "SELECT page_uid, pdf_x0, pdf_y0, validation_status, text_seen, region_json "
        "FROM visual_observations WHERE visual_run_id = ? ORDER BY observation_id",
        (vrid,),
    ).fetchall()


def _acquisition(row) -> dict:
    region = json.loads(row["region_json"]) if row["region_json"] else {}
    return region.get("acquisition") or {}


def _crop_clip(acq) -> list:
    return [acq.get("crop_x0"), acq.get("crop_y0"), acq.get("crop_x1"), acq.get("crop_y1")]


def _question_value_map(db, run_id) -> dict:
    """question_id -> claimed text for the low-trust questions of the run."""
    vrid = materialized_visual_run_id(run_id)
    col = build_collection_model(db, run_id, visual_run_id=vrid)
    graph = build_cross_drawing_graph(db, run_id)
    plan = plan_specialist_work(db, run_id, collection=col, graph=graph)
    snap = build_evidence_snapshot(db, run_id, collection=col, graph=graph)
    execution = run_from_plan(db, plan, collection=col, graph=graph, snapshot=snap)
    obs = {(d.page_uid, o.identity_key): o for d in col.drawings for o in d.observations}
    out = {}
    for q in execution.questions:
        if str(q.get("origin")) != "low_trust_observation":
            continue
        o = obs.get((q.get("page_uid"), q.get("subject_key")))
        text = getattr(o, "text_seen", None) if o is not None else None
        if text:
            out[str(q.get("question_id"))] = str(text)
    return out


def _run_pass(project, env, auth, responder):
    mock = InstrumentedMockProvider(responses={}, responder=responder)
    rep = run_live_pilot(
        project.db, project.config, project.run_id,
        authorization=auth, session=_session(mock, auth), env=env,
    )
    return rep, mock


def run_rehearsal(base: Path) -> dict:
    require_dev()
    root = Path(authorize_synthetic_data_dir(base))
    project = build_qualification_collection(root)
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: str(root)}
    try:
        snapshot0 = build_evidence_snapshot(
            project.db, project.run_id,
            collection=build_collection_model(project.db, project.run_id),
        )
        fingerprint = pilot_content_fingerprint(snapshot0)
        auth_off = LivePilotAuthorization(
            pilot_id="rehearsal", content_fingerprint=fingerprint,
            max_requests=MAX_REQUESTS, localized_escalation=False,
        )
        auth_on = replace(auth_off, localized_escalation=True)

        rel_to_uid = dict(project.mapping)
        uid_to_rel = {uid: rel for rel, uid in rel_to_uid.items()}
        scan_uid_to_values = {
            rel_to_uid["scan-small.pdf"]: ["9500"],
            rel_to_uid["scan-multi.pdf"]: ["9500", "5400"],
        }
        visual_rels = ("scan-small.pdf", "scan-multi.pdf", "unreadable.pdf")
        non_visual_pages = {rel_to_uid[rel] for rel in rel_to_uid if rel not in visual_rels}

        def responder_overview(request):
            page = request.images[0].page_uid if request.images else ""
            values = scan_uid_to_values.get(page, [])
            # Corrective action: the request contract now states the exact image
            # size and asks for normalized coordinates. Place each reading at a
            # distinct, realistic location so distinct subjects get distinct crops.
            positions = [(0.30, 0.30), (0.70, 0.70), (0.55, 0.45)]
            return json.dumps({"observations": [
                {"observation_type": "dimension", "text_seen": v,
                 "coordinate_space": "normalized",
                 "x_norm": positions[i % len(positions)][0],
                 "y_norm": positions[i % len(positions)][1],
                 "evidence_text": v, "confidence": "high"}
                for i, v in enumerate(values)
            ]})

        rep1, mock1 = _run_pass(project, env, auth_off, responder_overview)

        question_values = _question_value_map(project.db, project.run_id)

        def responder_crop(request):
            qid = str((request.context or {}).get("v2_question_id") or "")
            value = question_values.get(qid)
            if value is None or not request.images:
                return json.dumps({"observations": []})
            # The crop is centred on the subject, so its label sits at the image
            # centre; report that per the corrected normalized contract.
            return json.dumps({"observations": [
                {"observation_type": "dimension", "text_seen": value,
                 "coordinate_space": "normalized", "x_norm": 0.5, "y_norm": 0.5,
                 "box_norm": [0.4, 0.4, 0.6, 0.6],
                 "evidence_text": value, "confidence": "high"}
            ]})

        rep2, mock2 = _run_pass(project, env, auth_on, responder_crop)
        rep3, mock3 = _run_pass(project, env, auth_on, responder_crop)

        rows = _obs_rows(project.db, project.run_id)
        localized = [(r, _acquisition(r)) for r in rows
                     if _acquisition(r).get("render_kind") == LOCALIZED_RENDER_KIND]
        page_area = PAGE_W * PAGE_H
        crop_areas = []
        for _r, _a in localized:
            clip = _crop_clip(_a)
            if all(v is not None for v in clip):
                crop_areas.append(max(0.0, clip[2] - clip[0]) * max(0.0, clip[3] - clip[1]))
        truth = project.truth
        tp = sum(1 for gt in truth.discrepancies if any(gt.matches(f) for f in rep2.findings))
        fp = sum(1 for f in rep2.findings if not any(gt.matches(f) for gt in truth.discrepancies))
        fn = len(truth.discrepancies) - tp
        all_calls = mock1.calls + mock2.calls + mock3.calls
        qc = rep2.question_coverage or {}
        subjects = qc.get("subjects") or []
        resolved_subjects = [s for s in subjects if str(s.get("status")) == "resolved"]
        scan_multi_uid = rel_to_uid["scan-multi.pdf"]

        return {
            "type": "bim_review_engine.phase9_qualification_rehearsal",
            "synthetic": True,
            "confidential": False,
            "provider": "instrumented deterministic mock (no live call)",
            "live_calls": 0,
            "content_fingerprint": fingerprint,
            "source_pdfs_sha256": source_pdf_sha256(root / "phase9_qualification"),
            "pages": len(project.mapping),
            "passes": {
                "overview": {
                    "provider_requests": rep1.provider_requests,
                    "external_attempts": len(mock1.calls),
                    "necessary_follow_ups": rep1.necessary_follow_ups,
                    "rendered_regions": rep1.rendered_regions,
                    "engineering_complete": rep1.engineering_complete,
                    "open_question_origins": sorted({q["origin"] for q in rep1.open_questions}),
                    "dispatched_task_kinds": sorted({c.task_kind for c in mock1.calls}),
                },
                "escalation": {
                    "provider_requests": rep2.provider_requests,
                    "external_attempts": len(mock2.calls),
                    "rendered_regions": rep2.rendered_regions,
                    "engineering_complete": rep2.engineering_complete,
                    "dispatched_task_kinds": sorted({c.task_kind for c in mock2.calls}),
                    "dispatched_pages": sorted({uid_to_rel.get(c.page_uids[0], c.page_uids[0]) for c in mock2.calls if c.page_uids}),
                    "localized_acquisitions": len(localized),
                    "all_crops_smaller_than_page": bool(crop_areas) and all(0 < a < page_area for a in crop_areas),
                },
                "repeat": {
                    "provider_requests": rep3.provider_requests,
                    "external_attempts": len(mock3.calls),
                    "note": "the permanently-unreadable page is re-read each pass; resolved subjects are never re-dispatched",
                    "dispatched_task_kinds": sorted({c.task_kind for c in mock3.calls}),
                    "localized_redispatched": any(c.task_kind == "low_trust_observation" for c in mock3.calls),
                },
            },
            "native_only_pages_never_dispatched": not any(
                c.page_uids and c.page_uids[0] in non_visual_pages for c in all_calls
            ),
            "engineering": {
                "planted_discrepancies": len(truth.discrepancies),
                "true_positive": tp,
                "false_positive": fp,
                "false_negative": fn,
                "recall": (tp / len(truth.discrepancies)) if truth.discrepancies else 1.0,
                "findings": [f.to_dict() for f in rep2.findings],
            },
            "coverage": {
                "scan_multi_independent_subjects": sum(
                    1 for s in subjects if str(s.get("page_uid")) == scan_multi_uid
                ),
                "subjects_total": len(subjects),
                "subjects_resolved": len(resolved_subjects),
                "subjects_unresolved": len(subjects) - len(resolved_subjects),
                "unresolved_mandatory_questions": int(qc.get("unresolved_mandatory") or 0),
                "coverage_complete": bool(qc.get("complete")),
                "trusted_localized_subjects": sum(
                    1 for s in resolved_subjects
                    if LOCALIZED_RENDER_KIND in (s.get("render_kinds") or [])
                ),
                "raw_open_origins": sorted({q["origin"] for q in rep2.open_questions}),
                "trusted_localized_rows": sum(
                    1 for r, _a in localized
                    if str(r["validation_status"]).startswith("short_label_localized")
                ),
            },
            "durable": {
                "materialization": dict(rep2.materialization),
                "provider_outcomes": dict(rep2.provider_outcomes),
            },
            "notes": [
                "The mock never touches the network; live_requests stays 0.",
                "The unreadable page is a genuine unresolved readability gap and stays open.",
            ],
        }
    finally:
        project.db.close()


__all__ = ["run_rehearsal", "MAX_REQUESTS"]

