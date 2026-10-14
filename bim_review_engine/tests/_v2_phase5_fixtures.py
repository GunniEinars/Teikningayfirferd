"""V2 Phase 5 — synthetic engineering fixtures for the V1/V2 A/B qualification.

Every project is built as **real** drawing PDFs (PyMuPDF) driven through the
production extract → index path (``tests._pdf_fixture.run_pdf_run``). Both the V1
shipped stage and the V2 orchestrator therefore receive byte-identical source
drawings and the same canonical evidence — the precondition for a fair A/B.

The planted ground truth covers the Phase 5 fixture requirements: contradictory
and equivalent dimensions, complex/absent references, plans/sections/details,
dense annotation regions, repeated identifiers across drawings, revision changes,
incomplete evidence, incorrect model observations and unnecessary follow-up
requests.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from bim_engine.constants import SCHEMA_VERSION, VALID_QUARANTINED
from bim_engine.v2_qualification import (
    GroundTruthCase,
    GroundTruthDiscrepancy,
)
from bim_engine.visual_store import VisualStore
from tests._pdf_fixture import blank_pdf, drawing_pdf, run_pdf_run

# Grid band centres on the default axis layout: A-B => 297pt, B-C => 537pt.
AB = 297.0
BC = 537.0

# Identifier shape: <project>-<discipline>-<set>-<sheet>-<..>. Different
# discipline codes give the cross-discipline relationships a real basis.
PID = "77031"


def ident(sheet: str, *, discipline: str = "AR", rev: str = "A41") -> str:
    return f"{PID}-{discipline}-902-{sheet}-1-00-{rev}"


@dataclass(frozen=True)
class Project:
    name: str
    db: object
    config: object
    run_id: str
    mapping: dict
    truth: GroundTruthCase
    pages: dict


# ---------------------------------------------------------------------------
# Seeding helper for model observations (an *incorrect* model observation is a
# model input, never canonical evidence).
# ---------------------------------------------------------------------------


def seed_model_observations(db, run_id: str, *, count: int, page_uid: str,
                            source_identifier: str, vrid: str = "phase5-vis") -> str:
    """Record ``count`` low-trust model observations (a model claimed a reading).

    These are model-flagged and quarantined, so they must never re-authorize a
    paid read nor become a verified candidate.
    """
    from bim_engine.visual_schema import ValidatedObservation

    store = VisualStore(db)
    store.create_visual_run(
        vrid, run_id, "full_sheet", provider="fake", model="m",
        model_version="v1", prompt_version="1.0.0", response_schema_version="1.0.0",
        visual_rule_version="1.0.0", engine_version="phase5",
        schema_version=SCHEMA_VERSION, visual_config={}, manifest_fingerprint="fp",
        index_digest="dg", detection_id=None, authorized=False, is_live=False,
        budget={}, status="planned",
    )
    for i in range(count):
        obs = ValidatedObservation(
            observation_type="dimension", text_seen=str(1000 + i),
            evidence_text="model claim", pdf_x=100.0 + i, pdf_y=200.0 + i,
            element_identifier=f"GRID A-B #{i}", property_name="span_length",
            validation_status=VALID_QUARANTINED,
        )
        obs.compute_fingerprint(page_uid)
        store.record_observation(
            vrid, run_id, task_id=None, render_id=None, page_uid=page_uid,
            source_identifier=source_identifier, obs=obs, provider="fake",
            model="m", prompt_version="1.0.0", response_schema_version="1.0.0",
            input_fingerprint=f"f{i}",
        )
    return vrid


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


def _build(tmp_path: Path, name: str, pdfs: dict, *, edges=(), truth: GroundTruthCase,
           min_native_text_chars: int = 20, post=None) -> Project:
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, mapping = run_pdf_run(
        root, pdfs, edges=edges, min_native_text_chars=min_native_text_chars
    )
    if post is not None:
        post(db, run_id, mapping)
    return Project(
        name=name, db=db, config=cfg, run_id=run_id, mapping=mapping,
        truth=truth, pages=pdfs,
    )


def project_clean_plans(tmp_path: Path) -> Project:
    """Plans + a detail: one planted conflict, one equivalent band, one equal detail.

    A correct review surfaces exactly the planted A-B conflict and nothing else.
    """
    a, b, c = ident("20000"), ident("20100", discipline="ST"), ident("20300")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(
            p, number=a, dimensions=((AB, "7200"), (BC, "5400")),
            callouts=({"target": c, "marker_label": "C3", "glyph": "SECT"},),
        ),
        "plan-b.pdf": lambda p: drawing_pdf(
            p, number=b, dimensions=((AB, "7500"), (BC, "5400")),
        ),
        "detail-c.pdf": lambda p: drawing_pdf(
            p, number=c, dimensions=((AB, "7200"),),
        ),
    }
    truth = GroundTruthCase(
        name="clean_plans",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", a, b, ("7200", "7500")),),
        non_discrepancy_elements=("GRID B-C",),
        expected_open_origins=(),
        expected_necessary_follow_ups=0,
    )
    return _build(tmp_path, "clean_plans", pdfs,
                  edges=(("plan-a.pdf", "plan-b.pdf"), ("plan-a.pdf", "detail-c.pdf")),
                  truth=truth)


def project_unreadable_page(tmp_path: Path) -> Project:
    """A genuine cross-drawing conflict plus a scanned (unreadable) sheet."""
    a, b = ident("21000"), ident("21100", discipline="ST")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "8000"),)),
        "sect-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "8200"),)),
        # A scanned sheet with no text layer at all: genuinely unreadable
        # natively (it must stay an explicit, unresolved evidence gap).
        "scan-c.pdf": lambda p: blank_pdf(p),
    }
    truth = GroundTruthCase(
        name="unreadable_page",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", a, b, ("8000", "8200")),),
        unreadable_pages=1,
        # The scanned page is a genuine, must-keep-open native evidence gap.
        expected_open_origins=("native_evidence_incomplete",),
        expected_necessary_follow_ups=1,
    )
    return _build(tmp_path, "unreadable_page", pdfs,
                  edges=(("plan-a.pdf", "sect-b.pdf"),), truth=truth)


def project_absent_reference(tmp_path: Path) -> Project:
    """A drawing that references a sheet absent from the collection."""
    a = ident("22000")
    missing = ident("22999", discipline="VS")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(
            p, number=a, dimensions=((AB, "4000"), (BC, "4000")),
            callouts=({"target": missing, "marker_label": "D9", "glyph": "SECT"},),
        ),
    }
    truth = GroundTruthCase(
        name="absent_reference",
        expected_open_origins=("reference_resolution",),
        expected_necessary_follow_ups=0,
    )
    return _build(tmp_path, "absent_reference", pdfs, truth=truth)


def project_repeated_identifiers(tmp_path: Path) -> Project:
    """The same element label recurs across drawings; unrelated sheets must
    never be compared, and a revision change is a genuine difference."""
    a = ident("23000", rev="A41")
    b = ident("23100", discipline="ST", rev="A41")
    a_rev = ident("23000", rev="A42")  # a later revision of the same sheet number
    unrelated = ident("23900", discipline="VS")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "5000"),)),
        "plan-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "5000"),)),
        "plan-a-r2.pdf": lambda p: drawing_pdf(
            p, number=a_rev, dimensions=((AB, "5000"), (BC, "3300")),
        ),
        # Unrelated drawing with the same element label and a different value.
        "other.pdf": lambda p: drawing_pdf(
            p, number=unrelated, dimensions=((AB, "9999"),),
        ),
    }
    truth = GroundTruthCase(
        name="repeated_identifiers",
        # Only the a-vs-b (equal, no conflict) and a-vs-a_rev relation matter;
        # the unrelated 9999 must never be compared with anything.
        discrepancies=(),
        non_discrepancy_elements=("GRID A-B",),
        expected_open_origins=(),
        expected_necessary_follow_ups=0,
    )
    return _build(tmp_path, "repeated_identifiers", pdfs,
                  edges=(("plan-a.pdf", "plan-b.pdf"),
                         ("plan-a.pdf", "plan-a-r2.pdf")),
                  truth=truth)


def project_model_amplification(tmp_path: Path, *, count: int = 80) -> Project:
    """The DEMO21-shaped adversarial case: a large population of model-flagged
    observations that must produce **zero** authorized paid reads."""
    a, b = ident("24000"), ident("24100", discipline="ST")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "6000"),)),
        "plan-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "6000"),)),
    }

    def post(db, run_id, mapping):
        seed_model_observations(
            db, run_id, count=count, page_uid=mapping["plan-a.pdf"],
            source_identifier=a,
        )

    truth = GroundTruthCase(
        name="model_amplification",
        discrepancies=(),
        non_discrepancy_elements=("GRID A-B",),
        expected_open_origins=("low_trust_observation",),
        # No model-flagged observation may authorize a paid read.
        expected_necessary_follow_ups=0,
        expected_unnecessary_follow_ups=count,
    )
    return _build(tmp_path, "model_amplification", pdfs,
                  edges=(("plan-a.pdf", "plan-b.pdf"),), truth=truth, post=post)


def project_dense_annotations(tmp_path: Path) -> Project:
    """A dense annotation region: many dimension tokens that must not create
    spurious conflicts when the two related sheets agree."""
    a, b = ident("25000"), ident("25100", discipline="ST")
    dense = tuple((x, "7200") for x in (297.0 + (i % 2) * 240.0 for i in range(40)))
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=dense),
        "plan-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=dense),
    }
    truth = GroundTruthCase(
        name="dense_annotations",
        discrepancies=(),
        non_discrepancy_elements=("GRID A-B", "GRID B-C"),
        expected_open_origins=(),
        expected_necessary_follow_ups=0,
    )
    return _build(tmp_path, "dense_annotations", pdfs,
                  edges=(("plan-a.pdf", "plan-b.pdf"),), truth=truth)


def project_projection_truncation(tmp_path: Path) -> Project:
    """A sheet with more native spans than the canonical projection bound.

    The unresolved question is a *native/projection* gap: it must never
    authorize a paid perception, and it must keep the page partial.
    """
    a = ident("26000")
    dense = tuple((100.0 + i * 1.4, str(1000 + i)) for i in range(600))
    pdfs = {
        "dense.pdf": lambda p: drawing_pdf(p, number=a, dimensions=dense),
    }
    truth = GroundTruthCase(
        name="projection_truncation",
        expected_open_origins=("native_projection_truncated",),
        expected_necessary_follow_ups=0,
    )
    return _build(tmp_path, "projection_truncation", pdfs, truth=truth)


def project_many_unreadable(tmp_path: Path) -> Project:
    """Several genuinely unreadable sheets: every necessary read stays proposed
    (coverage is not silently completed), and none is suppressed."""
    a = ident("27000")
    pdfs = {"plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "5000"),))}
    for i in range(6):
        pdfs[f"scan-{i}.pdf"] = (lambda p: blank_pdf(p))
    truth = GroundTruthCase(
        name="many_unreadable",
        unreadable_pages=6,
        expected_open_origins=("native_evidence_incomplete",),
        expected_necessary_follow_ups=6,
    )
    return _build(tmp_path, "many_unreadable", pdfs, truth=truth)


def add_inferred_relationship(db, run_id: str, a_page_uid: str, b_page_uid: str) -> None:
    """Add an *unresolved* page→page edge (basis 'inferred').

    An inferred edge is a relationship the engine cannot confirm
    (``resolution_status = target_absent``). V1 still compares across it; V2
    requires a *resolved* relationship and raises an open question instead.
    """
    from bim_engine.index_store import stable_hash

    nodes = {
        n["page_uid"]: int(n["node_id"])
        for n in db.conn.execute(
            "SELECT node_id, page_uid FROM relationship_nodes "
            "WHERE run_id = ? AND node_type = 'page'",
            (run_id,),
        )
    }
    db.conn.execute(
        "INSERT OR IGNORE INTO relationship_edges (run_id, edge_type, src_node_id, "
        "dst_node_id, basis, confidence, edge_key) VALUES (?,?,?,?,?,?,?)",
        (run_id, "drawing_mentions_drawing", nodes[a_page_uid], nodes[b_page_uid],
         "inferred", 0.4, stable_hash("phase5-inferred", run_id, a_page_uid, b_page_uid)),
    )
    db.conn.commit()


def project_unresolved_relationship(tmp_path: Path) -> Project:
    """A conflict across an *unconfirmed* relationship (measured divergence).

    V1 compares across every page→page edge regardless of resolution; V2
    requires a resolved relationship (evidence on both endpoints) and raises a
    ``relationship_unresolved`` open question instead — the safer, stricter
    choice, reported here as a scoped divergence, not a silent miss.
    """
    a, b = ident("28000"), ident("28100", discipline="ST")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(p, number=a, dimensions=((AB, "7200"),)),
        "plan-b.pdf": lambda p: drawing_pdf(p, number=b, dimensions=((AB, "7500"),)),
    }
    truth = GroundTruthCase(
        name="unresolved_relationship",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", a, b, ("7200", "7500")),),
        expected_open_origins=("relationship_unresolved",),
        expected_necessary_follow_ups=0,
    )

    def post(db, run_id, mapping):
        add_inferred_relationship(db, run_id, mapping["plan-a.pdf"], mapping["plan-b.pdf"])

    return _build(tmp_path, "unresolved_relationship", pdfs, truth=truth, post=post)


ALL_PROJECTS = (
    project_clean_plans,
    project_unreadable_page,
    project_absent_reference,
    project_repeated_identifiers,
    project_model_amplification,
    project_dense_annotations,
    project_projection_truncation,
    project_many_unreadable,
)

#: Cases where V2 intentionally diverges from V1 (a documented design difference,
#: not a silent regression): V2 requires a *resolved* relationship before
#: comparing across drawings and raises an open question otherwise.
DIVERGENCE_PROJECTS = (project_unresolved_relationship,)
DIVERGENCE_NAMES = ("unresolved_relationship",)
