"""GUI V2 engineering acceptance — genuine source relationship + honest completion.

The first installed DEV GUI acceptance failed because the normal ``index`` stage
rebuilt the relationship graph and removed a native/raster edge that a synthetic
test helper had injected after indexing. ``candidate_pairs()`` became empty, no
dimension comparison ran, and the review was wrongly reported ``engineering_complete``.

These tests pin the two corrections, entirely offline (no live provider, no
network, DEV-gated synthetic root only):

1. the new synthetic acceptance fixture carries a **genuine** printed reference to
   the raster counterpart, so production reconciliation discovers the relationship
   and it **survives re-indexing** — no edge is injected;
2. the complete production sequence (extract -> index -> ... -> bridge
   ``pipeline --step visual --analysis-mode v2_engineering``) produces exactly one
   ``interpreted`` GRID A-B discrepancy, the GRID B-C matching control produces no
   finding, source evidence survives persistence, a replay neither duplicates nor
   re-dispatches, and no live provider request is made; and
3. when the relationship evidence is absent (zero candidate pairs), the review is
   **not** reported complete — an unresolved required comparison keeps coverage
   partial and is observable through the review contract.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from bim_engine.constants import VCAT_DIMENSION_CONFLICT
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.indexing import IndexingController
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database
from bim_engine.v2_dev_runtime import ENV_V2_DEV, ENV_V2_SYNTHETIC_ROOTS
from bim_engine.v2_engineering_policy import COMPARISON_NOT_PERFORMED_ORIGIN
from tests._pdf_fixture import run_pdf_run
from tests._v2_gui_acceptance_fixture import (
    NATIVE_FILENAME,
    NATIVE_NUMBER,
    RASTER_FILENAME,
    RASTER_NUMBER,
    PLANTED_CONFLICT,
    project_gui_acceptance,
)
from tests._v2_phase6_fixtures import scanned_from
from tests._v2_realistic_fixture import ident, realistic_dimension_pdf
from tools.v2_offline_fixture import build_fixture

REPO_ROOT = Path(__file__).resolve().parents[2]
BRIDGE = REPO_ROOT / "desktop" / "bridge" / "bim_bridge.py"


def _run_bridge_step(project, root: Path, step: str, extra: tuple[str, ...] = ()) -> dict:
    """Invoke one bridge pipeline step exactly as the Rust shell does."""
    env = dict(os.environ)
    env[ENV_V2_DEV] = "1"
    env[ENV_V2_SYNTHETIC_ROOTS] = str(root)
    args: list[str] = [
        "pipeline",
        "--data-dir", str(project.config.data_dir),
        "--run-id", project.run_id,
        "--step", step,
        "--phase", "full",
    ]
    args += list(extra)
    proc = subprocess.run(
        [sys.executable, str(BRIDGE), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
    )
    lines = (proc.stdout or "").strip().splitlines()
    assert lines, f"no bridge output; stderr={proc.stderr!r}"
    out = json.loads(lines[-1])
    assert out.get("ok") is True, out
    return out["data"]


def _run_bridge(project, root: Path, fixture: Path | None = None) -> dict:
    """Run the V2 visual step (the normal ``heild`` V2 invocation)."""
    extra = ["--analysis-mode", "v2_engineering", "--v2-localized-escalation"]
    if fixture is not None:
        extra += ["--offline-responses", str(fixture)]
    return _run_bridge_step(project, root, "visual", tuple(extra))


def _structured_fixture(
    project, root: Path, name: str = "responses.json", *, control: bool = False
) -> Path:
    document = build_fixture(project.config.data_dir, project.run_id, control=control)
    path = root / name
    path.write_text(json.dumps(document, ensure_ascii=False), encoding="utf-8")
    return path


def _conflict_findings(data: dict) -> list[dict]:
    """The run's dimension-conflict findings (the V2 report's finding shape)."""
    return [
        f for f in data.get("findings", [])
        if f.get("category") == VCAT_DIMENSION_CONFLICT
        or f.get("canonical_category") == VCAT_DIMENSION_CONFLICT
        or (f.get("element") and f.get("values"))
    ]


# ---------------------------------------------------------------------------
# 1. Genuine relationship discovery survives the production index/reconcile
# ---------------------------------------------------------------------------


def test_index_discovers_and_preserves_the_native_raster_relationship(tmp_path):
    project = project_gui_acceptance(tmp_path)
    try:
        graph = build_cross_drawing_graph(project.db, project.run_id)
        assert graph.resolved_page_pairs() == frozenset(
            {frozenset((project.native_page_uid, project.raster_page_uid))}
        )
        pair = graph.candidate_pairs()
        assert len(pair) == 1
        edge_types = {
            r.edge_type for r in graph.relationships
            if {r.source_page_uid, r.target_page_uid}
            == {project.native_page_uid, project.raster_page_uid}
        }
        assert "drawing_references_drawing" in edge_types
        # The reference is a real printed callout, not an injected edge.
        (ref,) = project.db.conn.execute(
            "SELECT reference_type, resolution_status FROM \"references\" "
            "WHERE run_id = ? AND normalized_identifier = ?",
            (project.run_id, RASTER_NUMBER),
        ).fetchall()
        assert ref["reference_type"] == "callout_target"
        assert ref["resolution_status"] == "resolved_unique"
        run_id = project.run_id
    finally:
        project.db.close()

    # Simulate the GUI's own `index` step on the prepared project: reconciliation is
    # cleared and rebuilt from stored evidence. The genuine relationship must
    # survive, because it rests on the printed reference rather than an injected row.
    db = Database(project.config.db_path)
    db.init_schema()
    try:
        IndexingController(db, project.config).index_run(run_id, force=True)
        graph = build_cross_drawing_graph(db, run_id)
        assert len(graph.resolved_page_pairs()) == 1
        assert len(graph.candidate_pairs()) == 1
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 2. The complete production pipeline, offline
# ---------------------------------------------------------------------------


def test_full_pipeline_yields_the_ab_discrepancy_and_the_bc_control(tmp_path):
    project = project_gui_acceptance(tmp_path)
    fixture = _structured_fixture(project, tmp_path)

    # Drive the exact production sequence the shell issues. `extract` already ran
    # (run_pdf_run -> ProcessingController); the bridge `index` step rebuilds the
    # relationship graph, then `detect`, then the V2 `visual` step.
    _run_bridge_step(project, tmp_path, "index")
    db = Database.open_readonly(project.config.db_path)
    try:
        after_index = build_cross_drawing_graph(db, project.run_id)
        assert len(after_index.resolved_page_pairs()) == 1
        assert len(after_index.candidate_pairs()) == 1
    finally:
        db.close()
    _run_bridge_step(project, tmp_path, "detect")

    data = _run_bridge(project, tmp_path, fixture)

    # No live provider, no external request; a DEV offline fixture was used.
    assert data["provider_live"] is False
    assert data["live_requests"] == 0
    assert data["provider_requests"] >= 1

    conflicts = _conflict_findings(data)
    assert len(conflicts) == 1, conflicts
    finding = conflicts[0]
    assert finding["element"] == PLANTED_CONFLICT["element"]
    assert finding["values"] == [
        PLANTED_CONFLICT["native_value"], PLANTED_CONFLICT["raster_value"],
    ]
    assert finding["evidence_class"] == "interpreted"
    # Exactly one candidate pair was compared and the discrepancy persisted once.
    assert data["persisted_findings"]["inserted"] == 1
    assert data["pipeline_diagnostics"]["counts"]["binding_reconstructed"] == 1

    # The comparison was genuinely performed on the related pair.
    assert data["pipeline_diagnostics"]["counts"]["comparison_ready_admitted"] >= 1

    # The A-B question is genuinely unresolved: an honest partial review.
    assert data["engineering_complete"] is False
    assert data["partial_coverage"] is True

    # Source page, coordinates and human-verification requirement persist.
    contract = None
    db = Database.open_readonly(project.config.db_path)
    try:
        contract = build_review_contract(db, project.run_id)
    finally:
        db.close()
    assert contract["analysis_mode"]["mode"] == "v2_engineering"
    v2 = contract["analysis_mode"]["v2"]
    assert v2["engineering_complete"] is False
    assert v2["partial_coverage"] is True
    assert v2["provider_fixture"]["kind"] == "offline_responses"
    contract_conflicts = [
        f for f in contract["findings"]
        if f["kind"] == "visual_finding" and f["category"] == VCAT_DIMENSION_CONFLICT
    ]
    assert len(contract_conflicts) == 1
    assert contract_conflicts[0]["evidence"]["source_locations"]
    assert not any(
        f["kind"] == "visual_finding" and f.get("element") == "GRID B-C"
        for f in contract["findings"]
    )


def test_grid_bc_matching_control_is_compared_and_produces_no_finding(tmp_path):
    project = project_gui_acceptance(tmp_path)
    fixture = _structured_fixture(project, tmp_path, "control.json", control=True)
    data = _run_bridge(project, tmp_path, fixture)

    # The matching control band is genuinely admitted for comparison (so its
    # absence of a finding is a real no-discrepancy result, not skipped work), and
    # no discrepancy is produced for it.
    assert data["pipeline_diagnostics"]["counts"]["comparison_ready_admitted"] >= 1
    assert _conflict_findings(data) == []
    assert [
        f for f in data["findings"] if f.get("element") == "GRID B-C"
    ] == []
    assert data["persisted_findings"]["inserted"] == 0


def test_pdf_report_surfaces_the_partial_engineering_review(tmp_path):
    from bim_engine.report_pdf import ReportOptions, collect_report_data

    project = project_gui_acceptance(tmp_path)
    fixture = _structured_fixture(project, tmp_path)
    _run_bridge(project, tmp_path, fixture)

    db = Database.open_readonly(project.config.db_path)
    try:
        data = collect_report_data(db, project.run_id, ReportOptions(scope="all"))
    finally:
        db.close()
    assert data["analysis_mode"]["mode"] == "v2_engineering"
    assert data["analysis_mode"]["v2"]["engineering_complete"] is False
    assert data["analysis_mode"]["v2"]["partial_coverage"] is True
    # The report must carry an explicit incomplete-review caveat.
    assert any("ÓLOKIN" in line for line in data["limitations"])


def test_complete_review_gets_no_incomplete_caveat(tmp_path):
    from types import SimpleNamespace

    from bim_engine.report_pdf import ReportOptions, collect_report_data
    from tests._pdf_fixture import drawing_pdf

    root = tmp_path / "complete"
    root.mkdir(parents=True, exist_ok=True)
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(
            p, number=ident("70000"), dimensions=((297.0, "7200"),)
        ),
        "plan-b.pdf": lambda p: drawing_pdf(
            p, number=ident("70100", discipline="ST"), dimensions=((297.0, "7500"),)
        ),
    }
    db, cfg, run_id, _ = run_pdf_run(root, pdfs)
    db.close()
    project = SimpleNamespace(config=cfg, run_id=run_id)
    data = _run_bridge(project, root)
    assert data["engineering_complete"] is True

    db = Database.open_readonly(cfg.db_path)
    try:
        report = collect_report_data(db, run_id, ReportOptions(scope="all"))
    finally:
        db.close()
    assert report["analysis_mode"]["v2"]["engineering_complete"] is True
    assert not any("ÓLOKIN" in line for line in report["limitations"])


def test_repeated_execution_does_not_duplicate_or_re_dispatch(tmp_path):
    project = project_gui_acceptance(tmp_path)
    fixture = _structured_fixture(project, tmp_path)
    first = _run_bridge(project, tmp_path, fixture)
    assert first["persisted_findings"]["inserted"] == 1

    second = _run_bridge(project, tmp_path, fixture)
    assert second["persisted_findings"]["inserted"] == 0
    assert second["live_requests"] == 0

    db = Database.open_readonly(project.config.db_path)
    try:
        row = db.conn.execute(
            "SELECT COUNT(*) AS n FROM visual_findings WHERE run_id = ?",
            (project.run_id,),
        ).fetchone()
        assert int(row["n"]) == 1
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 3. The original failure: empty candidate pairs must not read as complete
# ---------------------------------------------------------------------------


def _legacy_pdfs_without_relationship():
    """The accepted fixture's PDFs, but with NO printed cross-reference.

    This reproduces the shipped fixture's state after the normal ``index`` step
    rebuilt the graph (the injected helper edge was removed): the raster-only
    counterpart exists, but no source evidence relates it to the native sheet.
    """
    native = ident("60000")
    raster = ident("60100", discipline="ST")
    return {
        "native-a.pdf": lambda p: realistic_dimension_pdf(
            p, number=native, ab="9400", bc="5000", cd="3000", detail="2600",
            deterministic=True,
        ),
        "scan-b.pdf": lambda p: scanned_from(
            lambda q: realistic_dimension_pdf(
                q, number=raster, ab="9700", bc="5000", cd="3000", detail="2600",
                deterministic=True,
            ),
            p, deterministic=True,
        ),
    }


def test_empty_candidate_pairs_is_not_reported_complete(tmp_path):
    root = tmp_path / "empty_pairs"
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, _mapping = run_pdf_run(root, _legacy_pdfs_without_relationship())
    try:
        # The original failure state: no relationship evidence, no candidate pair.
        graph = build_cross_drawing_graph(db, run_id)
        assert graph.candidate_pairs() == ()
        assert graph.resolved_page_pairs() == frozenset()
    finally:
        db.close()

    class _Project:
        pass

    project = _Project()
    project.config = cfg
    project.run_id = run_id
    fixture = _structured_fixture(project, root)
    data = _run_bridge(project, root, fixture)

    # The raster sheet's comparison-ready reading was never compared, so the
    # review must not claim engineering completeness.
    assert data["engineering_complete"] is False
    assert data["partial_coverage"] is True
    origins = {q["origin"] for q in data["open_questions"]}
    assert COMPARISON_NOT_PERFORMED_ORIGIN in origins
    assert data["question_coverage"]["unresolved_mandatory"] >= 1
    assert _conflict_findings(data) == []

    # Observable through the existing review contract (GUI/report input).
    db = Database.open_readonly(cfg.db_path)
    try:
        contract = build_review_contract(db, run_id)
    finally:
        db.close()
    v2 = contract["analysis_mode"]["v2"]
    assert v2["engineering_complete"] is False
    assert v2["partial_coverage"] is True
    assert any(
        q["origin"] == COMPARISON_NOT_PERFORMED_ORIGIN for q in v2["open_questions"]
    )


def test_independent_native_drawings_are_not_flagged_incomplete(tmp_path):
    """The completion rule is narrow: it never punishes a plain independent set.

    Two natively-readable drawings with no cross-reference are legitimately
    independent. They must NOT be marked incomplete merely for that; only a page
    that *required an alternative read* and produced an *element-bound*,
    comparison-ready reading with no relationship is affected.
    """
    from types import SimpleNamespace

    from tests._pdf_fixture import drawing_pdf

    root = tmp_path / "independent"
    root.mkdir(parents=True, exist_ok=True)
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(
            p, number=ident("70000"), dimensions=((297.0, "7200"), (537.0, "5000"))
        ),
        "plan-b.pdf": lambda p: drawing_pdf(
            p, number=ident("70100", discipline="ST"), dimensions=((297.0, "7500"),)
        ),
    }
    db, cfg, run_id, _ = run_pdf_run(root, pdfs)  # no relationship evidence
    try:
        assert build_cross_drawing_graph(db, run_id).candidate_pairs() == ()
    finally:
        db.close()

    project = SimpleNamespace(config=cfg, run_id=run_id)
    data = _run_bridge(project, root)  # no fixture: deterministic, no dispatch
    assert data["provider_requests"] == 0
    assert data["live_requests"] == 0
    assert COMPARISON_NOT_PERFORMED_ORIGIN not in {
        q["origin"] for q in data["open_questions"]
    }
    assert data["engineering_complete"] is True


def test_new_fixture_source_differs_from_the_accepted_fixture(tmp_path):
    """The GUI acceptance material must be genuinely revised, not a byte copy.

    The new native sheet prints a counterpart callout, so its source bytes differ
    from the accepted Gate B native sheet (whose bytes carry no such reference).
    The offline-response bindings are regenerated per project in any case.
    """
    from tests._v2_gui_acceptance_fixture import gui_acceptance_pdfs

    builders = gui_acceptance_pdfs()
    new_native = tmp_path / "new-native.pdf"
    builders[NATIVE_FILENAME](new_native)
    accepted_native = tmp_path / "accepted-native.pdf"
    realistic_dimension_pdf(
        accepted_native, number=NATIVE_NUMBER, ab="9400", bc="5000", cd="3000",
        detail="2600", deterministic=True,
    )
    assert new_native.read_bytes() != accepted_native.read_bytes()
    # The raster counterpart is identified by its file name (a scan has no text).
    assert RASTER_FILENAME == f"{RASTER_NUMBER}.pdf"
