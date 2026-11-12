"""CORE 3B-P -- truthful PDF execution, coverage and provider-usage reporting.

Focused proof obligations for the confirmed Core 3B acceptance blocker:

* a V1 full visual pass with failures is never presented as a fully successful
  end-to-end execution or as full engineering coverage;
* a run with confirmed external provider responses is never described as
  "configured but unused" or "all analysis local";
* configured, attempted, used and unknown provider states stay distinct;
* existing V1 comparison findings remain visible after a later visual failure;
* both production PDF kinds read the same contract projection;
* V2 offline/partial/failed behaviour is unchanged.

The fixtures are synthetic. No installed or production data is read or written.
The persisted Core 3BF evidence run is reproduced separately by the report
(CORE3BP_PDF_TRUTH_CORRECTION.md); this module uses disposable databases.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import fitz
import pytest

from bim_engine.detection import DetectionController
from bim_engine.report_pdf import (
    ReportOptions,
    build_review_report_pdf,
    collect_report_data,
)
from bim_engine.review_contract import build_review_contract
from bim_engine.storage import Database

from tests._core3b_revision_fixture import build_revision_column_pdf
from tests._pdf_fixture import run_pdf_run
from tests.test_phase5d_report import _populated_db

NUMBER = "21031-TC-902-20000-1"
GENERATED_AT = "2026-10-27T12:00:00+00:00"


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def base_run(tmp_path_factory):
    """One real synthetic cross-revision run with two valid V1 comparison findings."""
    root = tmp_path_factory.mktemp("core3bp-base")
    db, cfg, run_id, _mapping = run_pdf_run(
        root,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    try:
        DetectionController(
            db, replace(cfg, native_dimension_comparison_enabled=True)
        ).detect(run_id)
    finally:
        db.close()
    return root, cfg, run_id


def _copy_run(base_run, tmp_path: Path) -> tuple[Database, str]:
    _root, cfg, run_id = base_run
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "bim_review.sqlite3"
    shutil.copy2(cfg.db_path, db_path)
    return Database(db_path), run_id


def _page_uids(db: Database, run_id: str) -> list[str]:
    return [
        str(row["page_uid"])
        for row in db.conn.execute(
            "SELECT page_uid FROM run_pages WHERE run_id = ? ORDER BY page_uid",
            (run_id,),
        )
    ]


def _add_full_run(
    db: Database,
    run_id: str,
    *,
    status: str,
    provider: str,
    is_live: bool,
    tasks: dict[str, int] | None = None,
    coverage: dict[str, int] | None = None,
    responses: list[dict] | None = None,
    model: str | None = None,
    error_message: str | None = None,
) -> str:
    """Persist one full visual pass plus its task/coverage/provider evidence."""
    vrid = f"vis-core3bp-{status}-{provider}-{len(_page_uids(db, run_id))}"
    suffix = abs(hash((run_id, vrid))) % 100000
    vrid = f"{vrid}-{suffix}"
    started = datetime.now(timezone.utc).isoformat()
    with db.transaction() as cur:
        cur.execute(
            """
            INSERT INTO visual_runs (
                visual_run_id, run_id, phase, status, provider, model, model_version,
                prompt_version, response_schema_version, visual_rule_version,
                visual_config_json, manifest_fingerprint, index_digest, detection_id,
                engine_version, schema_version, authorized, is_live, budget_json,
                started_at, notes, skills_enabled
            ) VALUES (?, ?, 'full', ?, ?, ?, NULL, 'test', 'test', 'test',
                      NULL, NULL, NULL, NULL, 'test', 18, ?, ?, NULL, ?, NULL, 0)
            """,
            (vrid, run_id, status, provider, model, int(is_live), int(is_live), started),
        )
        task_counts = tasks or {}
        task_index = 0
        for task_status, count in task_counts.items():
            for _ in range(int(count)):
                cur.execute(
                    """
                    INSERT INTO visual_tasks (
                        visual_run_id, run_id, task_kind, page_uid, target_page_uid,
                        finding_id, relationship_edge_id, region_json, context_json,
                        priority, status, attempts, max_attempts, claimed_at,
                        completed_at, error, dedupe_key, created_at
                    ) VALUES (?, ?, 'page_overview', NULL, NULL, NULL, NULL, NULL,
                              NULL, 100, ?, 1, 2, NULL, NULL, NULL, ?, ?)
                    """,
                    (
                        vrid,
                        run_id,
                        task_status,
                        f"core3bp-{task_index}",
                        started,
                    ),
                )
                if task_status == "failed" and error_message:
                    cur.execute(
                        """
                        INSERT INTO visual_task_errors (
                            visual_run_id, task_id, attempt, error_type, message,
                            created_at
                        ) VALUES (?, NULL, 1, 'NotVisualizableError', ?, ?)
                        """,
                        (vrid, error_message, started),
                    )
                task_index += 1
        coverage_counts = coverage or {}
        page_uids = _page_uids(db, run_id) or ["synthetic-page"]
        page_index = 0
        for coverage_status, count in coverage_counts.items():
            for _ in range(int(count)):
                page_uid = page_uids[page_index % len(page_uids)]
                cur.execute(
                    """
                    INSERT INTO visual_coverage (
                        visual_run_id, run_id, scope_kind, scope_key, status,
                        detail_json, updated_at
                    ) VALUES (?, ?, 'page', ?, ?, NULL, ?)
                    """,
                    (vrid, run_id, page_uid, coverage_status, started),
                )
                page_index += 1
        for index, response in enumerate(responses or []):
            cur.execute(
                """
                INSERT INTO visual_model_responses (
                    visual_run_id, task_id, attempt, request_fingerprint, provider,
                    model, http_status, ok, transport_status, raw_response,
                    parsed_ok, validation_errors_json, usage_json, latency_ms,
                    created_at
                ) VALUES (?, NULL, 1, ?, ?, ?, ?, ?, ?, NULL, ?, NULL, NULL,
                          NULL, ?)
                """,
                (
                    vrid,
                    f"core3bp-request-{index}",
                    response.get("provider", provider),
                    response.get("model", model),
                    response.get("http_status"),
                    int(response.get("ok", 0)),
                    response.get("transport_status"),
                    int(response.get("parsed_ok", 0)),
                    started,
                ),
            )
    return vrid


def _record_v2_mode(db: Database, run_id: str, **fields) -> None:
    payload = {
        "mode": "v2_engineering",
        "scheme_version": "1.0.0",
        "pipeline_versions": {},
        "execution_status": "completed",
        "engineering_complete": True,
        "partial_coverage": False,
        "provider_live": False,
        "live_requests": 0,
        "unresolved_mandatory": 0,
        "unresolved_advisory": 0,
        "open_questions": [],
        **fields,
    }
    db.add_event(
        run_id, "analysis_mode_selected", json.dumps(payload, sort_keys=True)
    )


def _external_responses(count: int = 8, *, http_status: int = 200) -> list[dict]:
    return [
        {
            "provider": "deepseek",
            "model": "deepseek-flash",
            "http_status": http_status,
            "ok": 1,
            "transport_status": "ok",
            "parsed_ok": 1,
        }
        for _ in range(count)
    ]


def _refused_responses(count: int = 3) -> list[dict]:
    return [
        {
            "provider": "deepseek",
            "model": "deepseek-flash",
            "http_status": None,
            "ok": 0,
            "transport_status": "refused",
            "parsed_ok": 0,
        }
        for _ in range(count)
    ]


def _scripted_responses(count: int = 3) -> list[dict]:
    return [
        {
            "provider": "scripted_fixture",
            "model": None,
            "http_status": None,
            "ok": 1,
            "transport_status": "ok",
            "parsed_ok": 1,
        }
        for _ in range(count)
    ]


def _pdf_text(path: Path) -> str:
    doc = fitz.open(str(path))
    try:
        return "\n".join(doc[i].get_text() for i in range(doc.page_count))
    finally:
        doc.close()


def _normalise(text: str) -> str:
    return " ".join(text.replace("\u00ad", "").split())


def _build_pdf(
    tmp_path: Path, db: Database, run_id: str, kind: str, *, name: str
) -> str:
    out = tmp_path / f"{name}-{kind}.pdf"
    build_review_report_pdf(
        db,
        run_id,
        options=ReportOptions(
            scope="all",
            report_kind=kind,
            include_evidence=False,
            generated_at=GENERATED_AT,
        ),
        output_path=out,
    )
    return _normalise(_pdf_text(out))


def _pdfs(tmp_path: Path, db: Database, run_id: str, name: str) -> dict[str, str]:
    return {
        kind: _build_pdf(tmp_path, db, run_id, kind, name=name)
        for kind in ("management", "detailed")
    }


def _assert_no_false_local(texts: dict[str, str]) -> None:
    for kind, text in texts.items():
        assert "Öll greining í skýrslunni er staðbundin" not in text, kind
        assert "Uppsett en ekki notuð" not in text, kind


def _assert_no_false_full(texts: dict[str, str]) -> None:
    for kind, text in texts.items():
        assert "Full verkfræðileg þekja" not in text, kind


def _assert_revision_findings_preserved(texts: dict[str, str]) -> None:
    for kind, text in texts.items():
        assert "Breyting á málsetningu milli teikningaútgáfa" in text, kind
        assert "COLUMN TYPE S2" in text, kind


def _assert_phase3_finding_preserved(texts: dict[str, str]) -> None:
    for kind, text in texts.items():
        assert (
            "Óvænt tvítekning auðkennis" in text
            or "Tvö blöð bera sama auðkenni teikningar" in text
        ), kind


# ---------------------------------------------------------------------------
# 1-5: provider accounting states
# ---------------------------------------------------------------------------


def test_v1_legacy_online_discloses_confirmed_external_responses(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed",
            provider="deepseek",
            is_live=True,
            tasks={"completed": 8},
            coverage={"full": 2},
            responses=_external_responses(8),
            model="deepseek-flash",
        )
        contract = build_review_contract(db, run_id)
        v1 = contract["analysis_mode"]["v1"]
        assert v1["execution_status"] == "completed"
        assert v1["provider_state"] == "external_confirmed"
        accounting = v1["provider_accounting"]
        assert accounting["used_external"] is True
        assert accounting["external_provider_responses"] == 8
        assert accounting["external_ok_responses"] == 8
        assert accounting["external_parsed_ok_responses"] == 8
        assert accounting["http_status_counts"] == {"200": 8}
        assert accounting["local_refused_provider_responses"] == 0
        assert accounting["scripted_provider_responses"] == 0

        data = collect_report_data(
            db, run_id, ReportOptions(scope="all", include_evidence=False)
        )
        assert data["ai"]["provider_used"] is True
        assert data["ai"]["external_provider_responses"] == 8

        texts = _pdfs(tmp_path, db, run_id, "external")
        _assert_no_false_local(texts)
        assert "Staðfest utanaðkomandi" in texts["management"]
        assert "staðfest utanaðkomandi AI (8)" in texts["management"]
        assert "Staðfest utanaðkomandi svör 8" in texts["detailed"]
        assert "HTTP-staða 200: 8" in texts["detailed"]
        _assert_revision_findings_preserved(texts)
    finally:
        db.close()


def test_v1_configured_provider_with_zero_requests_is_not_usage(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed",
            provider="deepseek",
            is_live=True,
            tasks={"completed": 3},
            coverage={"full": 2},
            responses=[],
            model="deepseek-flash",
        )
        v1 = build_review_contract(db, run_id)["analysis_mode"]["v1"]
        assert v1["provider_state"] == "configured_not_invoked"
        accounting = v1["provider_accounting"]
        assert accounting["configured"] is True
        assert accounting["used_external"] is False
        assert accounting["external_provider_responses"] == 0

        texts = _pdfs(tmp_path, db, run_id, "configured")
        _assert_no_false_local(texts)
        assert "Uppsett en engin köllun" in texts["detailed"]
        assert "AI uppsett en engin köllun" in texts["management"]
        assert "staðfest utanaðkomandi AI" not in texts["management"]
        assert "nei (engin köllun skráð)" in texts["detailed"]
    finally:
        db.close()


def test_v1_live_attempt_refused_locally_is_not_external_usage(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed_with_failures",
            provider="deepseek",
            is_live=True,
            tasks={"failed": 3},
            coverage={"failed": 2},
            responses=_refused_responses(3),
            model="deepseek-flash",
            error_message="refused: No API key available for the configured provider.",
        )
        v1 = build_review_contract(db, run_id)["analysis_mode"]["v1"]
        assert v1["provider_state"] == "attempted_refused_locally"
        accounting = v1["provider_accounting"]
        assert accounting["used_external"] is False
        assert accounting["external_provider_responses"] == 0
        assert accounting["local_refused_provider_responses"] == 3

        texts = _pdfs(tmp_path, db, run_id, "refused")
        _assert_no_false_local(texts)
        assert "hafnað staðbundið" in texts["management"]
        assert "3 tilraun(ir) hafnað staðbundið" in texts["detailed"]
        assert "staðfest utanaðkomandi AI" not in texts["management"]
        assert "Lokið með villum" in texts["management"]
        assert "nei (tilraun hafnað staðbundið)" in texts["detailed"]
    finally:
        db.close()


def test_v1_null_provider_is_local_and_not_live(base_run, tmp_path):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed",
            provider="null",
            is_live=False,
            tasks={"completed": 3},
            coverage={"full": 2},
            responses=[],
        )
        v1 = build_review_contract(db, run_id)["analysis_mode"]["v1"]
        assert v1["provider_state"] == "offline_local"
        assert v1["provider_accounting"]["used_external"] is False
        assert v1["provider_accounting"]["configured"] is False

        texts = _pdfs(tmp_path, db, run_id, "null-provider")
        assert "Staðbundin greining (engin AI-sending)" in texts["management"]
        assert (
            "Staðbundin greining (engin utanaðkomandi sending)"
            in texts["detailed"]
        )
        assert "staðfest utanaðkomandi AI" not in texts["management"]
        assert "Líkan í beinni notkun já" not in texts["detailed"]
    finally:
        db.close()


def test_v1_scripted_fixture_is_local_not_live(base_run, tmp_path):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed",
            provider="scripted_fixture",
            is_live=False,
            tasks={"completed": 3},
            coverage={"full": 2},
            responses=_scripted_responses(3),
        )
        v1 = build_review_contract(db, run_id)["analysis_mode"]["v1"]
        assert v1["provider_state"] == "scripted_local"
        accounting = v1["provider_accounting"]
        assert accounting["scripted_provider_responses"] == 3
        assert accounting["used_external"] is False

        texts = _pdfs(tmp_path, db, run_id, "scripted")
        assert "prófunarsvör" in texts["management"].lower()
        assert "Staðbundin prófun (scripted fixture)" in texts["detailed"]
        assert "Prófunarsvör 3" in texts["detailed"]
        assert "staðfest utanaðkomandi AI" not in texts["management"]
        assert "nei (prófunarsvör)" in texts["detailed"]
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 6-9: V1 visual execution and coverage
# ---------------------------------------------------------------------------


def test_v1_visual_completed_successfully_keeps_rule_coverage(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed",
            provider="null",
            is_live=False,
            tasks={"completed": 3},
            coverage={"full": 2},
        )
        contract = build_review_contract(db, run_id)
        v1 = contract["analysis_mode"]["v1"]
        assert v1["execution_status"] == "completed"
        assert contract["analysis_coverage"]["overall_status"] in (
            "analyzed_with_findings",
            "analyzed_with_no_reportable_findings",
        )
        assert contract["analysis_coverage"]["engineering_rules"] == "complete"

        texts = _pdfs(tmp_path, db, run_id, "visual-ok")
        assert "Framkvæmdarstaða Lokið" in texts["management"]
        assert "Greiningarstaða Lokið" in texts["detailed"]
        for kind, text in texts.items():
            # CR22: an ordinary completed V1 rule/visual pass is stated as
            # "engineering rules ran", not as full engineering coverage. A
            # package can have complete reading coverage with limited engineering
            # coverage (no comparable subject / no applicable check).
            # The PDF text extractor loses some Icelandic glyphs in this bold
            # label; match the stable ASCII core and reject the old overclaim.
            assert "reglur keyr" in text, kind
            assert "Full verkfr" not in text, kind
            assert "Full verkfræðileg þekja" not in text, kind
            assert "Lokið með villum" not in text, kind
            assert "Hlutaþekja" not in text, kind
        _assert_revision_findings_preserved(texts)
    finally:
        db.close()


def test_v1_visual_completed_with_three_failed_tasks_is_not_full(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed_with_failures",
            provider="deepseek",
            is_live=True,
            tasks={"failed": 3},
            coverage={"failed": 2},
            responses=_refused_responses(3),
            model="deepseek-flash",
            error_message="refused: No API key available for the configured provider.",
        )
        contract = build_review_contract(db, run_id)
        v1 = contract["analysis_mode"]["v1"]
        assert v1["execution_status"] == "completed_with_failures"
        full = v1["full_visual"]
        assert full["tasks_total"] == 3
        assert full["tasks_failed"] == 3
        assert full["tasks_completed"] == 0
        assert full["pages_failed"] == 2
        assert contract["analysis_coverage"]["overall_status"] == "partially_analyzed"
        assert contract["analysis_coverage"]["engineering_rules"] == "partial"
        assert contract["analysis_coverage"]["visual_pass_complete"] is False
        assert contract["analysis_coverage"]["visual_pass_limitations"]

        texts = _pdfs(tmp_path, db, run_id, "visual-failed")
        _assert_no_false_full(texts)
        for kind, text in texts.items():
            assert "Lokið með villum" in text, kind
            assert "3 af 3 sjónrænum verkum mistókust" in text, kind
            assert "Hlutaþekja" in text, kind
            assert "V1 SJÓNRÆN GREINING" in text, kind
        _assert_revision_findings_preserved(texts)
    finally:
        db.close()


def test_v1_visual_failed_before_any_success_is_failed_not_completed(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="failed",
            provider="deepseek",
            is_live=True,
            tasks={"failed": 3},
            coverage={"failed": 2},
            responses=_refused_responses(3),
            model="deepseek-flash",
            error_message="provider failed before a successful response",
        )
        v1 = build_review_contract(db, run_id)["analysis_mode"]["v1"]
        assert v1["execution_status"] == "failed"

        texts = _pdfs(tmp_path, db, run_id, "visual-hard-failed")
        _assert_no_false_full(texts)
        assert "Mistókst - sjónræn greining tókst ekki" in texts["management"]
        assert "V1 SJÓNRÆN GREINING: Mistókst" in texts["detailed"]
        assert "Hlutaþekja" in texts["management"]
    finally:
        db.close()


def test_v1_detection_succeeded_visual_failed_preserves_valid_findings(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        # The detection stage is already complete and has two valid comparison
        # findings before the later visual pass fails.
        before = build_review_contract(db, run_id)
        assert before["counts"]["total"] >= 3
        assert before["counts"]["revision_change_findings"] == 2

        _add_full_run(
            db,
            run_id,
            status="failed",
            provider="deepseek",
            is_live=True,
            tasks={"failed": 3},
            coverage={"failed": 2},
            responses=_refused_responses(3),
            model="deepseek-flash",
            error_message="provider failed before a successful response",
        )
        after = build_review_contract(db, run_id)
        assert after["counts"]["total"] == before["counts"]["total"]
        assert after["counts"]["revision_change_findings"] == 2
        assert [f["finding_id"] for f in after["findings"]] == [
            f["finding_id"] for f in before["findings"]
        ]

        texts = _pdfs(tmp_path, db, run_id, "preserve-findings")
        _assert_revision_findings_preserved(texts)
        _assert_no_false_full(texts)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 10-12: V2 remains truthful
# ---------------------------------------------------------------------------


def test_v2_explicitly_offline_reports_zero_provider_requests(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _record_v2_mode(
            db,
            run_id,
            execution_status="completed",
            engineering_complete=True,
            provider_live=False,
            live_requests=0,
        )
        contract = build_review_contract(db, run_id)
        v2 = contract["analysis_mode"]["v2"]
        assert v2["provider_live"] is False
        assert v2["live_requests"] == 0
        data = collect_report_data(
            db, run_id, ReportOptions(scope="all", include_evidence=False)
        )
        assert data["ai"]["provider_state"] == "offline_local"
        assert data["ai"]["provider_used"] is False

        texts = _pdfs(tmp_path, db, run_id, "v2-offline")
        assert "Staðbundin greining (engin AI-sending)" in texts["management"]
        assert (
            "Staðbundin greining (engin utanaðkomandi sending)"
            in texts["detailed"]
        )
        assert "staðfest utanaðkomandi AI" not in texts["management"]
        # An explicit offline V2 run may truthfully say the analysis is local.
        assert (
            "Öll greining í skýrslunni er staðbundin" in texts["detailed"]
        )
        assert "Uppsett en ekki notuð" not in texts["detailed"]
    finally:
        db.close()


def test_v2_live_flag_with_zero_requests_is_not_external_usage(
    base_run, tmp_path
):
    """A V2 live flag with no recorded request is not proof of provider use."""
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _record_v2_mode(
            db,
            run_id,
            execution_status="completed",
            engineering_complete=False,
            partial_coverage=True,
            provider_live=True,
            live_requests=0,
            unresolved_mandatory=1,
        )
        workspace = collect_report_data(
            db, run_id, ReportOptions(scope="all", include_evidence=False)
        )
        assert workspace["ai"]["provider_state"] == "configured_not_invoked"
        assert workspace["ai"]["provider_used"] is False
        texts = _pdfs(tmp_path, db, run_id, "v2-live-zero")
        assert "AI uppsett en engin köllun" in texts["management"]
        assert "staðfest utanaðkomandi AI" not in texts["management"]
        # The durable V2 record has no response count; do not invent zero.
        assert "Staðfest utanaðkomandi svör —" in texts["detailed"]
    finally:
        db.close()


def test_v2_partial_unavailable_local_ocr_is_partial(base_run, tmp_path):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _record_v2_mode(
            db,
            run_id,
            execution_status="completed",
            engineering_complete=False,
            partial_coverage=True,
            provider_live=False,
            live_requests=0,
            unresolved_mandatory=4,
            open_questions=[
                {
                    "question_id": f"q{i}",
                    "origin": "ocr",
                    "status": "open",
                    "statement": "local OCR unavailable",
                }
                for i in range(4)
            ],
        )
        texts = _pdfs(tmp_path, db, run_id, "v2-partial")
        assert (
            "Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta"
            in texts["management"]
        )
        assert "Hlutaþekja - 4 óleyst atriði" in texts["management"]
        assert "V2 verkfræðileg keyrsla" in texts["management"]
        assert "Full verkfræðileg þekja" not in texts["management"]
        _assert_phase3_finding_preserved(texts)
    finally:
        db.close()


def test_v2_failed_stage_preserves_earlier_findings(base_run, tmp_path):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _record_v2_mode(
            db,
            run_id,
            execution_status="failed",
            engineering_complete=False,
            partial_coverage=True,
            provider_live=False,
            live_requests=0,
            failure_reason="synthetic V2 stage failure",
        )
        texts = _pdfs(tmp_path, db, run_id, "v2-failed")
        assert "Mistókst" in texts["management"]
        assert "V2 VERKFRÆÐILEG KEYRSLA MISTÓKST" in texts["detailed"]
        assert "Full verkfræðileg þekja" not in texts["management"]
        assert "Hlutaþekja - V2 keyrsla mistókst" in texts["management"]
        _assert_phase3_finding_preserved(texts)
    finally:
        db.close()


# ---------------------------------------------------------------------------
# 13-16: indeterminate accounting, legacy metadata, staleness, repeatability
# ---------------------------------------------------------------------------


def test_provider_accounting_absent_is_reported_as_unknown(base_run, tmp_path):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed",
            provider="deepseek",
            is_live=True,
            tasks={"completed": 3},
            coverage={"full": 2},
            responses=[],
            model="deepseek-flash",
        )
        # A legacy database with no response-accounting table at all.
        db.conn.execute(
            "ALTER TABLE visual_model_responses RENAME TO visual_model_responses_legacy"
        )
        db.conn.commit()
        v1 = build_review_contract(db, run_id)["analysis_mode"]["v1"]
        assert v1["provider_state"] == "unknown"
        assert v1["provider_accounting"]["available"] is False

        texts = _pdfs(tmp_path, db, run_id, "accounting-unknown")
        _assert_no_false_local(texts)
        assert "Óvíst" in texts["management"]
        assert "Ekki staðfest" in texts["detailed"]
        assert "Ekki er hægt að staðfesta hvort utanaðkomandi" in texts["detailed"]
    finally:
        db.close()


def test_historical_run_without_visual_metadata_stays_truthful(tmp_path):
    db, _cfg, _src, _sheet, _puid, _ids = _populated_db(tmp_path)
    try:
        contract = build_review_contract(db, "run-1")
        v1 = contract["analysis_mode"]["v1"]
        assert v1["available"] is False
        assert v1["provider_state"] == "no_visual_pass"
        texts = _pdfs(tmp_path, db, "run-1", "legacy")
        assert (
            "engin sjónræn AI-keyrsla skráð" in texts["management"]
        )
        assert "Engin sjónræn greining skráð" in texts["detailed"]
        assert "Öll greining í skýrslunni er staðbundin" not in texts["detailed"]
    finally:
        db.close()


def test_stale_historical_run_keeps_failure_and_marks_source_stale(tmp_path):
    db, cfg, run_id, _mapping = run_pdf_run(
        tmp_path,
        {
            "a.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="A", size=500
            ),
            "b.pdf": lambda path: build_revision_column_pdf(
                path, number=NUMBER, issue="B", size=550
            ),
        },
    )
    try:
        DetectionController(
            db, replace(cfg, native_dimension_comparison_enabled=True)
        ).detect(run_id)
        _add_full_run(
            db,
            run_id,
            status="completed_with_failures",
            provider="deepseek",
            is_live=True,
            tasks={"failed": 3},
            coverage={"failed": 2},
            responses=_refused_responses(3),
            model="deepseek-flash",
            error_message="refused: No API key available for the configured provider.",
        )
        # Change one source after detection. The result is historical, not current.
        build_revision_column_pdf(
            Path(cfg.source_root) / "b.pdf", number=NUMBER, issue="B", size=600
        )
        contract = build_review_contract(db, run_id)
        assert contract["source_freshness"]["stale"] is True
        assert contract["counts"]["stale"] == contract["counts"]["total"]
        assert contract["counts"]["current"] == 0
        assert contract["analysis_mode"]["v1"]["execution_status"] == (
            "completed_with_failures"
        )
        texts = _pdfs(tmp_path, db, run_id, "stale")
        for kind, text in texts.items():
            assert "UPPRUNAGÖGN BREYT" in text, kind
            assert "Lokið með villum" in text, kind
            assert "3 af 3 sjónrænum verkum mistókust" in text, kind
        assert "Breyting á málsetningu milli teikningaútgáfa" in texts["detailed"]
    finally:
        db.close()


def test_repeated_report_generation_from_unchanged_records_is_stable(
    base_run, tmp_path
):
    db, run_id = _copy_run(base_run, tmp_path)
    try:
        _add_full_run(
            db,
            run_id,
            status="completed_with_failures",
            provider="deepseek",
            is_live=True,
            tasks={"failed": 3},
            coverage={"failed": 2},
            responses=_refused_responses(3),
            model="deepseek-flash",
            error_message="refused: No API key available for the configured provider.",
        )
        first = _pdfs(tmp_path, db, run_id, "repeat-first")
        second = _pdfs(tmp_path, db, run_id, "repeat-second")
        assert first == second

        first_contract = build_review_contract(db, run_id)
        second_contract = build_review_contract(db, run_id)
        assert first_contract["counts"] == second_contract["counts"]
        assert [f["finding_id"] for f in first_contract["findings"]] == [
            f["finding_id"] for f in second_contract["findings"]
        ]
        assert first_contract["analysis_mode"] == second_contract["analysis_mode"]
    finally:
        db.close()
