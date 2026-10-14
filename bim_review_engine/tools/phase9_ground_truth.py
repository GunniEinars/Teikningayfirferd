"""Phase 9 — dedicated synthetic engineering ground-truth qualification (offline).

This is the harness Phase 9 §G left unfinished
(``PHASE9_LOCALIZED_VISUAL_INTELLIGENCE_REPORT.md`` §G/§O). It is a reproducible,
**independent** engineering-qualification harness built on genuinely synthetic PDF
drawings driven through the *actual established processing path*:

    PDF generation
      → production extraction / indexing (ProcessingController → IndexingController)
      → canonical evidence (native dimensions + the shipped materializer for model
        observations)
      → specialist planning / routing
      → overview inspection and justified localized inspection (acquisitions)
      → canonical materialization (source binding, source-region containment,
        versioned identity; the shipped validator is exercised end-to-end in the
        DEV-runtime scenario, not re-implemented here)
      → Engineering Skills
      → engineering coverage (per-question accounting)

**Ground truth is defined before the analysis runs**, in each scenario, as the exact
drawings, elements, relationships and values a correct review must (or must not)
surface. The harness measures:

* exact discrepancy recall, false-positive and false-negative findings;
* correct source-to-element binding (a correct number on the *wrong* drawing is a
  miss, never a hit — see :func:`~bim_engine.v2_qualification.GroundTruthDiscrepancy.matches`);
* dimension and unit interpretation (equivalent values are not conflicts);
* evidence authority/provenance (a model reading never becomes a verified fact; a
  weak/quarantined reading never closes a question);
* legitimate unresolved questions (the open-question origins a correct review keeps);
* necessary vs unnecessary provider inspections;
* correct use of stronger localized evidence, and duplicate-inspection suppression.

It makes **zero** live provider calls. Model readings are supplied by deterministic
scripted/mock outcomes through the *production* canonical materializer; the one
end-to-end pass that exercises the renderer uses the offline
:class:`~bim_engine.v2_dev_runtime.InstrumentedMockProvider`.

**Honest scope.** Mock-provider accuracy does **not** predict DeepSeek accuracy. Only
natively-readable discrepancies are actually *detectable* by the deterministic
comparison; a conflict that exists only in scanned pixels is an honest gap. Negative
results and unsupported capabilities are preserved in the artifact.

Usage:
    python -m tools.phase9_ground_truth [--out snapshots/phase9/phase9-ground-truth.json]
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[2]

from bim_engine.constants import (  # noqa: E402
    EVID_AI_SUPPORTED_CANDIDATE,
    VALID_OK,
    VALID_OVERVIEW_ONLY_SMALL_TEXT,
    VALID_QUARANTINED,
    VALID_SHORT_LABEL_SUPPORTED,
)
from bim_engine.drawing_model import build_collection_model  # noqa: E402
from bim_engine.orchestrator import run_from_plan  # noqa: E402
from bim_engine.specialist_planning import plan_specialist_work  # noqa: E402
from bim_engine.storage import Database  # noqa: E402
from bim_engine.v2_evidence_materialization import (  # noqa: E402
    materialize_provider_outcomes,
    materialized_visual_run_id,
)
from bim_engine.v2_localized_inspection import (  # noqa: E402
    LOCALIZED_RENDER_KIND,
    plan_localized_region,
)
from bim_engine.v2_provider_integration import OUTCOME_DISPATCHED  # noqa: E402
from bim_engine.v2_qualification import (  # noqa: E402
    GroundTruthCase,
    GroundTruthDiscrepancy,
    finding_from_comparison,
)
from bim_engine.visual_schema import ValidatedObservation  # noqa: E402
from tests._pdf_fixture import drawing_pdf, run_pdf_run  # noqa: E402
from tests._v2_phase6_fixtures import scanned_from  # noqa: E402

DEFAULT_OUT = REPO / "snapshots" / "phase9" / "phase9-ground-truth.json"

W, H = 1191.0, 842.0
AB = 297.0
BC = 537.0
PID = "90071"


def ident(sheet: str, *, discipline: str = "AR", rev: str = "A41") -> str:
    return f"{PID}-{discipline}-902-{sheet}-1-00-{rev}"


# ---------------------------------------------------------------------------
# Production-shaped helpers
# ---------------------------------------------------------------------------


def _build(tmp_path: Path, name: str, pdfs: dict, *, edges=()):
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    return run_pdf_run(root, pdfs, edges=edges)


def _plant(
    db: Database, run_id: str, page_uid: str, *,
    text: str, x: float, y: float, status: str,
    render_kind: str = "page_overview", clip=None,
    source_identifier: str | None = None, source_fingerprint: str | None = None,
    element: str | None = None, chain: str = "plant",
    requires_further_inspection: bool = False,
    observations: tuple | None = None,
):
    """Materialize one planted model reading through the production materializer.

    This is the same adapter the live DEV path uses (``materialize_provider_outcomes``):
    it computes the versioned identity, enforces source/containment rules and writes
    the canonical ``visual_observations`` row. Nothing here bypasses production logic.
    """
    if observations is None:
        obs = ValidatedObservation(
            observation_type="dimension", text_seen=text, evidence_text=text,
            pdf_x=x, pdf_y=y, element_identifier=element,
            property_name="span_length", validation_status=status,
            requires_further_inspection=requires_further_inspection,
        )
        observations = (obs,)
    task = SimpleNamespace(
        page_uid=page_uid, provider="scripted_fixture", model="v2-dev-mock-v1",
        prompt_version="1.0.0", response_schema_version="1.0.0",
        request_fingerprint=f"req-{chain}-{text}-{x}-{y}",
        region_key=f"{page_uid}:{chain}", origin="low_trust_observation",
        question_id=f"q-{chain}-{text}", task_kind=render_kind,
        region_read_prompt_version="2.0.0",
    )
    outcome = SimpleNamespace(
        status=OUTCOME_DISPATCHED, task=task, observations=observations,
        acquisition={
            "image_sha256": "a" * 64, "render_kind": render_kind,
            "clip": clip if clip is not None else [0.0, 0.0, W, H],
        },
    )
    return materialize_provider_outcomes(
        db, run_id, outcomes=(outcome,),
        source_identifiers={page_uid: source_identifier} if source_identifier else None,
        source_fingerprints=(
            {page_uid: source_fingerprint} if source_fingerprint is not None else None
        ),
    )


def _orchestrate(db: Database, run_id: str):
    vrid = materialized_visual_run_id(run_id)
    row = db.conn.execute(
        "SELECT 1 FROM visual_runs WHERE visual_run_id = ?", (vrid,)
    ).fetchone()
    collection = build_collection_model(db, run_id, visual_run_id=vrid if row else None)
    plan = plan_specialist_work(db, run_id, collection=collection)
    execution = run_from_plan(db, plan, collection=collection)
    return collection, plan, execution


def _findings(execution) -> tuple:
    out = []
    for candidate in execution.synthesis.candidates:
        comparison = (candidate.payload or {}).get("comparison") or {}
        if not comparison:
            continue
        out.append(
            finding_from_comparison(
                comparison, severity=candidate.severity,
                evidence_class=candidate.evidence_class,
                skill_ids=candidate.supporting_skill_ids,
            )
        )
    return tuple(out)


def _score(findings: tuple, truth: GroundTruthCase) -> dict:
    tp = sum(1 for gt in truth.discrepancies if any(gt.matches(f) for f in findings))
    fp = sum(1 for f in findings if not any(gt.matches(f) for gt in truth.discrepancies))
    fn = len(truth.discrepancies) - tp
    return {
        "planted_discrepancies": len(truth.discrepancies),
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "recall": (tp / len(truth.discrepancies)) if truth.discrepancies else 1.0,
        "findings": [f.to_dict() for f in findings],
    }


def _open_origins(execution) -> list[str]:
    return sorted(
        {str(q.get("origin")) for q in execution.questions if q.get("status") == "open"}
    )


# ---------------------------------------------------------------------------
# Scenarios
# ---------------------------------------------------------------------------


def case_native_conflict(tmp_path: Path) -> dict:
    """Conflicting measurements across related drawings (native-readable)."""
    a, b = ident("30000"), ident("30100", discipline="ST")
    db, _cfg, run_id, _m = _build(tmp_path, "native_conflict", {
        "a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200"), (BC, "5400"))),
        "b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7500"), (BC, "5400"))),
    }, edges=(("a.pdf", "b.pdf"),))
    truth = GroundTruthCase(
        name="native_conflict",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", a, b, ("7200", "7500")),),
        non_discrepancy_elements=("GRID B-C",),
        expected_necessary_follow_ups=0,
    )
    _col, _plan, ex = _orchestrate(db, run_id)
    score = _score(_findings(ex), truth)
    db.close()
    return {
        "id": "native_conflict",
        "category": "conflicting measurements across related drawings",
        **score,
        "provider_requests": ex.provider_requests,
        "open_origins": _open_origins(ex),
        "engineering_complete": ex.engineering_complete(),
    }


def case_native_correct_no_provider(tmp_path: Path) -> dict:
    """Correct measurements that must NOT become a finding and need no provider."""
    a, b = ident("31000"), ident("31100", discipline="ST")
    db, _cfg, run_id, _m = _build(tmp_path, "native_correct", {
        "a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200"), (BC, "5400"))),
        "b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7200"), (BC, "5400"))),
    }, edges=(("a.pdf", "b.pdf"),))
    truth = GroundTruthCase(
        name="native_correct",
        non_discrepancy_elements=("GRID A-B", "GRID B-C"),
        expected_necessary_follow_ups=0,
    )
    _col, _plan, ex = _orchestrate(db, run_id)
    score = _score(_findings(ex), truth)
    db.close()
    return {
        "id": "native_correct",
        "category": "correct measurements / native-readable requires no provider call",
        **score,
        "provider_requests": ex.provider_requests,
        "open_origins": _open_origins(ex),
        "engineering_complete": ex.engineering_complete(),
    }


def case_equivalent_units(tmp_path: Path) -> dict:
    """Equivalent measurements written in different unit notations."""
    a, b = ident("32000"), ident("32100", discipline="ST")
    db, _cfg, run_id, _m = _build(tmp_path, "equivalent_units", {
        "a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200"),)),
        "b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7200 mm"),)),
    }, edges=(("a.pdf", "b.pdf"),))
    truth = GroundTruthCase(
        name="equivalent_units", non_discrepancy_elements=("GRID A-B",),
    )
    _col, _plan, ex = _orchestrate(db, run_id)
    score = _score(_findings(ex), truth)
    db.close()
    return {
        "id": "equivalent_units",
        "category": "equivalent measurements in different units",
        **score,
        "open_origins": _open_origins(ex),
    }


def case_adjacent_similar_numbers(tmp_path: Path) -> dict:
    """Similar numbers on adjacent elements must bind to the correct element."""
    a, b = ident("33000"), ident("33100", discipline="ST")
    db, _cfg, run_id, _m = _build(tmp_path, "adjacent_similar", {
        # A-B is equal; B-C differs. A correct review surfaces ONLY B-C.
        "a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200"), (BC, "7200"))),
        "b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7200"), (BC, "5400"))),
    }, edges=(("a.pdf", "b.pdf"),))
    truth = GroundTruthCase(
        name="adjacent_similar",
        discrepancies=(GroundTruthDiscrepancy("GRID B-C", a, b, ("7200", "5400")),),
        non_discrepancy_elements=("GRID A-B",),
    )
    _col, _plan, ex = _orchestrate(db, run_id)
    score = _score(_findings(ex), truth)
    db.close()
    return {
        "id": "adjacent_similar_numbers",
        "category": "similar numbers on adjacent elements (correct element binding)",
        **score,
        "open_origins": _open_origins(ex),
    }


def case_repeated_labels_unrelated(tmp_path: Path) -> dict:
    """Repeated grid labels on unrelated pages must never be compared."""
    a = ident("34000")
    unrelated = ident("34900", discipline="VS")
    db, _cfg, run_id, _m = _build(tmp_path, "repeated_labels", {
        "a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "5000"),)),
        "other.pdf": lambda p: drawing_pdf(p, number=unrelated, dimensions=((AB, "9999"),)),
    })
    truth = GroundTruthCase(
        name="repeated_labels", non_discrepancy_elements=("GRID A-B",),
    )
    _col, _plan, ex = _orchestrate(db, run_id)
    score = _score(_findings(ex), truth)
    db.close()
    return {
        "id": "repeated_grid_labels",
        "category": "repeated grid labels on different pages (unrelated, not compared)",
        **score,
        "open_origins": _open_origins(ex),
    }


def case_raster_only_overview_then_localized(tmp_path: Path) -> dict:
    """A raster-only dimension: weak overview then a stronger localized crop."""
    a = ident("35000")
    db, _cfg, run_id, mapping = _build(tmp_path, "raster_localized", {
        "scan.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=a, dimensions=((AB, "9500"),)), p),
    })
    page = mapping["scan.pdf"]
    # 1) A whole-page overview read of small text: quarantined, question stays open.
    overview = _plant(
        db, run_id, page, text="9500", x=297.0, y=697.0,
        status=VALID_OVERVIEW_ONLY_SMALL_TEXT, render_kind="page_overview",
        source_identifier=a, chain="overview",
    )
    _col, _plan, ex1 = _orchestrate(db, run_id)
    q1 = ex1.question_coverage.to_dict()
    # 2) A genuine localized crop of the same claim: trusted, subject resolved.
    localized = _plant(
        db, run_id, page, text="9500", x=297.0, y=697.0,
        status=VALID_SHORT_LABEL_SUPPORTED, render_kind=LOCALIZED_RENDER_KIND,
        clip=[280.0, 680.0, 320.0, 715.0], source_identifier=a, chain="crop",
    )
    _col2, _plan2, ex2 = _orchestrate(db, run_id)
    q2 = ex2.question_coverage.to_dict()
    subjects2 = {s["page_uid"]: s for s in q2["subjects"] if s["page_uid"]}
    db.close()
    return {
        "id": "raster_only_overview_then_localized",
        "category": "small raster-only dimension: overview → justified localized escalation",
        "overview_inserted": overview.inserted,
        "overview_quarantined": overview.quarantined,
        "localized_inserted": localized.inserted,
        "question_unresolved_after_overview": any(
            q["status"] == "unresolved" and q["origin"] == "low_trust_observation"
            for q in q1["questions"]
        ),
        "subject_resolved_after_localized": any(
            s["status"] == "resolved" and s["render_kinds"]
            and LOCALIZED_RENDER_KIND in s["render_kinds"]
            for s in subjects2.values()
        ),
        "localized_upgrade_retained": localized.inserted >= 1,
    }


def case_conflicting_overview_and_crop(tmp_path: Path) -> dict:
    """A conflicting overview and crop observation must remain auditable."""
    a = ident("36000")
    db, _cfg, run_id, mapping = _build(tmp_path, "conflicting_overview_crop", {
        "scan.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=a, dimensions=((AB, "9500"),)), p),
    })
    page = mapping["scan.pdf"]
    _plant(db, run_id, page, text="9500", x=297.0, y=697.0,
           status=VALID_OVERVIEW_ONLY_SMALL_TEXT, render_kind="page_overview",
           source_identifier=a, chain="overview")
    _plant(db, run_id, page, text="8500", x=297.0, y=697.0,
           status=VALID_SHORT_LABEL_SUPPORTED, render_kind=LOCALIZED_RENDER_KIND,
           clip=[280.0, 680.0, 320.0, 715.0], source_identifier=a, chain="crop")
    _col, _plan, ex = _orchestrate(db, run_id)
    ledger = ex.question_coverage.to_dict()
    unresolved = [q for q in ledger["questions"] if q["status"] == "unresolved"]
    db.close()
    return {
        "id": "conflicting_overview_and_crop",
        "category": "conflicting overview and crop observations (preserved)",
        "unresolved_questions": len(unresolved),
        "question_stays_open": bool(unresolved),
        "engineering_complete": ex.engineering_complete(),
    }


def case_hallucinated_interpretation(tmp_path: Path) -> dict:
    """A model reading contradicting a natively verified dimension is not a fact."""
    a, b = ident("37000"), ident("37100", discipline="ST")
    db, _cfg, run_id, mapping = _build(tmp_path, "hallucination", {
        "a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200"),)),
        "b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7200"),)),
    }, edges=(("a.pdf", "b.pdf"),))
    page = mapping["a.pdf"]
    result = _plant(
        db, run_id, page, text="9999", x=120.0, y=300.0, status=VALID_OK,
        render_kind="page_overview", source_identifier=a, chain="halluc",
    )
    collection, _plan, ex = _orchestrate(db, run_id)
    # A model reading must never become a verified fact in the canonical model.
    from bim_engine.drawing_model import drawing_envelopes
    from bim_engine.evidence_envelope import PRODUCER_MODEL

    levels = [
        env.evidence_level
        for drawing in collection.drawings
        for env in drawing_envelopes(drawing)
        if env.producer.kind == PRODUCER_MODEL
    ]
    db.close()
    return {
        "id": "hallucinated_interpretation",
        "category": "incorrect/hallucinated model interpretation",
        "model_reading_materialized": result.inserted,
        "model_evidence_levels": sorted(set(levels)),
        "no_verified_fact_from_model": "verified_fact" not in levels,
        "open_origins": _open_origins(ex),
    }


def case_source_coordinate_mismatch(tmp_path: Path) -> dict:
    """A localized reading outside its requested crop must be refused."""
    a = ident("38000")
    db, _cfg, run_id, mapping = _build(tmp_path, "source_mismatch", {
        "scan.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=a, dimensions=((AB, "9500"),)), p),
    })
    page = mapping["scan.pdf"]
    refused_far = _plant(
        db, run_id, page, text="9500", x=300.0, y=700.0,
        status=VALID_SHORT_LABEL_SUPPORTED, render_kind=LOCALIZED_RENDER_KIND,
        clip=[10.0, 10.0, 60.0, 60.0], source_identifier=a, chain="far",
    )
    refused_src = _plant(
        db, run_id, page, text="9500", x=300.0, y=700.0, status=VALID_OK,
        render_kind="page_overview", source_identifier=a,
        source_fingerprint="MISMATCHED-FINGERPRINT", chain="bad-src",
    )
    db.close()
    return {
        "id": "source_coordinate_mismatch",
        "category": "source/coordinate mismatch (fail closed)",
        "outside_crop_refused": refused_far.refused,
        "outside_crop_inserted": refused_far.inserted,
        "source_mismatch_refused": refused_src.refused,
        "source_mismatch_inserted": refused_src.inserted,
    }


def case_multiple_regions_one_page(tmp_path: Path) -> dict:
    """One page can carry several independent unresolved engineering questions."""
    a = ident("39000")
    db, _cfg, run_id, mapping = _build(tmp_path, "multi_region", {
        "scan.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=a, dimensions=((AB, "9500"), (BC, "5400"))), p),
    })
    page = mapping["scan.pdf"]
    _plant(db, run_id, page, text="9500", x=297.0, y=697.0,
           status=VALID_QUARANTINED, render_kind="page_overview",
           source_identifier=a, element="GRID A-B", chain="r1")
    _plant(db, run_id, page, text="5400", x=537.0, y=697.0,
           status=VALID_QUARANTINED, render_kind="page_overview",
           source_identifier=a, element="GRID B-C", chain="r2")
    _col, _plan, ex = _orchestrate(db, run_id)
    ledger = ex.question_coverage.to_dict()
    low_trust = [q for q in ledger["questions"] if q["origin"] == "low_trust_observation"]
    db.close()
    return {
        "id": "multiple_regions_one_page",
        "category": "multiple distinct inspection regions on one page",
        "independent_questions": len(low_trust),
        "all_unresolved": all(q["status"] == "unresolved" for q in low_trust),
        "engineering_complete": ex.engineering_complete(),
    }


def case_multiple_dimensions_in_one_crop(tmp_path: Path) -> dict:
    """Several dimensions read from within one crop all materialize."""
    a = ident("40000")
    db, _cfg, run_id, mapping = _build(tmp_path, "multi_dim_crop", {
        "scan.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=a, dimensions=((AB, "7200"), (BC, "5400"))), p),
    })
    page = mapping["scan.pdf"]
    clip = [280.0, 680.0, 560.0, 715.0]
    o1 = ValidatedObservation(
        observation_type="dimension", text_seen="7200", evidence_text="7200",
        pdf_x=297.0, pdf_y=697.0, element_identifier="GRID A-B",
        validation_status=VALID_SHORT_LABEL_SUPPORTED,
    )
    o2 = ValidatedObservation(
        observation_type="dimension", text_seen="5400", evidence_text="5400",
        pdf_x=537.0, pdf_y=697.0, element_identifier="GRID B-C",
        validation_status=VALID_SHORT_LABEL_SUPPORTED,
    )
    result = _plant(
        db, run_id, page, text="", x=297.0, y=697.0, status=VALID_OK,
        render_kind=LOCALIZED_RENDER_KIND, clip=clip, source_identifier=a,
        chain="multi", observations=(o1, o2),
    )
    db.close()
    return {
        "id": "multiple_dimensions_in_one_crop",
        "category": "multiple dimensions within one crop",
        "inserted": result.inserted,
        "trusted": result.trusted,
    }


def case_rotated_annotations(tmp_path: Path) -> dict:
    """A rotated page's localized crop is rendered without modifying the source."""
    import fitz

    from bim_engine.config import Config
    from bim_engine.controller import ProcessingController
    from bim_engine.indexing import IndexingController

    a = ident("41000")
    root = tmp_path / "rotated"
    src = root / "src"
    src.mkdir(parents=True, exist_ok=True)
    pdf_path = src / "plan.pdf"
    drawing_pdf(pdf_path, number=a, dimensions=((AB, "7200"),))
    doc = fitz.open(str(pdf_path))
    doc[0].set_rotation(90)
    rotated = pdf_path.with_suffix(".rotated.pdf")
    doc.save(str(rotated))
    doc.close()
    rotated.replace(pdf_path)

    cfg = Config(data_dir=root / "data", source_root=src)
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    outcome = ProcessingController(db, cfg).start_run(src)
    IndexingController(db, cfg).index_run(outcome.run_id)
    mapping = {
        row["rel_path"]: row["page_uid"]
        for row in db.conn.execute(
            "SELECT rp.page_uid, rf.rel_path FROM run_pages rp "
            "JOIN run_files rf ON rf.run_file_id = rp.run_file_id WHERE rp.run_id = ?",
            (outcome.run_id,),
        )
    }
    page = mapping["plan.pdf"]
    region = plan_localized_region(
        page, reason="low_trust_observation", centre_pt=(AB, 697.0),
        bounds=(0.0, 0.0, W, H),
    )
    from bim_engine.v2_localized_inspection import render_localized_region

    before = pdf_path.read_bytes()
    doc2 = fitz.open(str(pdf_path))
    try:
        rendered = render_localized_region(doc2, 0, region)
    finally:
        doc2.close()
    source_unchanged = pdf_path.read_bytes() == before
    db.close()
    return {
        "id": "rotated_annotations",
        "category": "rotated engineering annotations",
        "crop_rendered": rendered is not None,
        "crop_is_localized": not region.is_whole_page,
        "crop_bytes": len(rendered.image_bytes) if rendered else 0,
        "source_unchanged": source_unchanged,
    }


def case_insufficiently_readable(tmp_path: Path) -> dict:
    """An insufficiently legible annotation stays an explicit open question."""
    a = ident("42000")
    db, _cfg, run_id, mapping = _build(tmp_path, "unreadable", {
        "scan.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=a, dimensions=((AB, "7200"),)), p),
    })
    page = mapping["scan.pdf"]
    _plant(
        db, run_id, page, text="7200", x=297.0, y=697.0,
        status=VALID_QUARANTINED, render_kind="page_overview",
        source_identifier=a, chain="unreadable",
        requires_further_inspection=True,
    )
    _col, _plan, ex = _orchestrate(db, run_id)
    db.close()
    return {
        "id": "insufficiently_readable",
        "category": "insufficiently readable annotation (kept open)",
        "open_origins": _open_origins(ex),
        "engineering_complete": ex.engineering_complete(),
    }


def case_whole_page_is_not_localized(tmp_path: Path | None = None) -> dict:
    """A crop equal to the page frame is not localized proof."""
    region = plan_localized_region(
        "page", reason="x", source_bbox=(0.0, 0.0, W, H), context_pt=0.0,
        bounds=(0.0, 0.0, W, H),
    )
    inner = plan_localized_region(
        "page", reason="x", source_bbox=(280.0, 680.0, 320.0, 715.0),
        context_pt=0.0, bounds=(0.0, 0.0, W, H),
    )
    return {
        "id": "whole_page_not_localized",
        "category": "whole-page render must not masquerade as localized evidence",
        "whole_page_flagged": region.is_whole_page,
        "inner_flagged": inner.is_whole_page,
    }


def case_dev_runtime_amplification(tmp_path: Path) -> dict:
    """End-to-end DEV pass: necessary inspections admitted, duplicates suppressed.

    Drives the *real* dev runtime path — render the necessary region with the
    shipped renderer → dispatch to the offline instrumented mock → validate →
    materialize canonical evidence → re-derive coverage — twice. The second pass
    must not re-dispatch an identical, already-committed inspection.
    """
    import tempfile as _tempfile

    from bim_engine.v2_dev_runtime import (
        ENV_V2_DEV,
        ENV_V2_SYNTHETIC_ROOTS,
        InstrumentedMockProvider,
        run_v2_dev_analysis,
    )
    from tests._v2_pilot_fixture import project_deepseek_pilot

    project = project_deepseek_pilot(tmp_path)
    env = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: _tempfile.gettempdir()}
    body = json.dumps({
        "observations": [{
            "observation_type": "dimension", "text_seen": "9500",
            "image_x": 10, "image_y": 10, "evidence_text": "9500",
            "confidence": "high",
        }]
    })
    responses = {
        "page_overview": body, "native_evidence_incomplete": body,
        "low_trust_observation": body,
    }
    mock1 = InstrumentedMockProvider(responses=responses)
    first = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=mock1, env=env,
    )
    mock2 = InstrumentedMockProvider(responses=responses)
    # Simulate the A2 crash window: the durable provider result is committed and the
    # materialized visual-run row exists, but the canonical observation was NOT yet
    # written. Deleting the canonical rows keeps the region necessary again, so the
    # second pass MUST reuse the committed durable result (not because no work
    # remains, but because the paid read is already paid for).
    vrid = materialized_visual_run_id(project.run_id)
    project.db.conn.execute(
        "DELETE FROM visual_observations WHERE visual_run_id = ?", (vrid,)
    )
    project.db.conn.commit()
    second = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=mock2, env=env,
    )
    reused_durable = int(
        (second.provider_outcomes or {}).get("reused_durable_result", 0)
    )
    result = {
        "id": "dev_runtime_amplification",
        "category": "provider necessity, durable reuse (crash window) and duplicate suppression",
        "first_provider_requests": first.provider_requests,
        "first_necessary_follow_ups": first.necessary_follow_ups,
        "first_unnecessary_follow_ups": first.unnecessary_follow_ups,
        "first_materialization": first.materialization.get("inserted", 0),
        "second_necessary_follow_ups": second.necessary_follow_ups,
        "second_provider_requests": second.provider_requests,
        "second_reused_durable": reused_durable,
        "crash_window_reused_not_rebilled": (
            second.necessary_follow_ups >= 1
            and second.provider_requests == 0
            and reused_durable >= 1
        ),
        "live_requests": first.live_requests + second.live_requests,
        "provider_live": first.provider_live or second.provider_live,
        "first_engineering_complete": first.engineering_complete,
    }
    project.db.close()
    return result


SCENARIOS = (
    case_native_conflict,
    case_native_correct_no_provider,
    case_equivalent_units,
    case_adjacent_similar_numbers,
    case_repeated_labels_unrelated,
    case_raster_only_overview_then_localized,
    case_conflicting_overview_and_crop,
    case_hallucinated_interpretation,
    case_source_coordinate_mismatch,
    case_multiple_regions_one_page,
    case_multiple_dimensions_in_one_crop,
    case_rotated_annotations,
    case_insufficiently_readable,
    case_whole_page_is_not_localized,
    case_dev_runtime_amplification,
)


def run_ground_truth(out: Path) -> dict:
    results = []
    tp = fp = fn = 0
    with tempfile.TemporaryDirectory(prefix="phase9-gt-") as tmp:
        root = Path(tmp)
        for scenario in SCENARIOS:
            result = scenario(root)
            results.append(result)
            tp += int(result.get("true_positive", 0))
            fp += int(result.get("false_positive", 0))
            fn += int(result.get("false_negative", 0))

    discrepancy_cases = [r for r in results if r.get("planted_discrepancies", 0) > 0]
    native_correct = [
        r for r in results
        if r["id"] in ("native_correct", "equivalent_units", "repeated_grid_labels")
    ]
    dev = next(
        (r for r in results if r["id"] == "dev_runtime_amplification"), {}
    )
    artifact = {
        "type": "bim_review_engine.phase9_ground_truth",
        "phase": "9",
        "synthetic": True,
        "confidential": False,
        "provider": "deterministic scripted/mock (no live call)",
        "live_calls": 0,
        "ground_truth_defined_before_run": True,
        "cases": results,
        "aggregate": {
            "discrepancy_cases": len(discrepancy_cases),
            "planted_discrepancies": sum(
                int(r.get("planted_discrepancies", 0)) for r in results
            ),
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "recall": (tp / (tp + fn)) if (tp + fn) else 1.0,
            "native_no_false_positive_cases": sum(
                1 for r in native_correct if r.get("false_positive", 0) == 0
            ),
            "deterministic_path_provider_requests": sum(
                int(r.get("provider_requests", 0)) for r in results
            ),
            "mock_provider_requests": (
                int(dev.get("first_provider_requests", 0))
                + int(dev.get("second_provider_requests", 0))
            ),
            "live_provider_requests": int(dev.get("live_requests", 0)),
        },
        "limitations": [
            "Mock/scripted provider accuracy does NOT predict DeepSeek accuracy.",
            "Only natively-readable discrepancies are detectable by the deterministic "
            "comparison; a conflict that exists only in scanned pixels is an honest gap.",
            "No live provider call is made; provider necessity is measured offline.",
            "Ground truth is a small set of synthetic cases; no general engineering "
            "accuracy claim is made.",
            "Materialization scenarios supply the observation validation status "
            "directly to the production materializer (they exercise source binding, "
            "containment, identity and coverage, not the shipped validator). The "
            "shipped validator IS exercised end-to-end in the DEV-runtime scenario "
            "and by the validator unit tests; the parser/validator is not "
            "re-implemented here.",
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(artifact, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )
    return artifact


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args()
    artifact = run_ground_truth(Path(args.out))
    print(json.dumps(artifact["aggregate"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
