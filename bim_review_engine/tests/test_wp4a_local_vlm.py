"""WP4A — local VLM adapter and advisory-assistance integration tests.

These tests exercise the production selection/validation/cache/control paths with
a deterministic fake model. Real local inference is proven separately by
``snapshots/wp4a`` (it needs the external model assets and is not part of CI).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from bim_engine.config import Config
from bim_engine.local_vlm import (
    LocalLlamaCppProvider,
    LocalVlmUnavailable,
    load_local_vlm_assets,
    local_vlm_status,
)
from bim_engine.storage import Database
from bim_engine.vision import ImageInput, VisionRequest, VisionResponse, VisionUsage
from bim_engine.vlm_assist import (
    ABSTAIN,
    VlmParseError,
    VlmSelection,
    build_request,
    parse_selection,
    plan_vlm_tasks,
    run_vlm_assist,
    validate_selection,
    response_schema,
)

from _seed import seed_run, span


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _insert_annotation(
    db: Database,
    *,
    run_id: str,
    page_uid: str,
    key: str,
    text: str = "190",
    status: str = "ambiguous",
    reason: str = "more than one structural-profile designation lies along this side",
    evidence: dict | None = None,
    association: dict | None = None,
) -> None:
    db.conn.execute(
        """
        INSERT INTO dimension_annotations (
            annotation_key, run_id, page_uid, stage, status, printed_text,
            printed_value, orientation, text_bbox_json, scale_agreement,
            termination_json, alternatives_json, association_json,
            comparison_eligible, reason, evidence_json, extractor_version,
            created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '{}', '[]', ?, 0, ?, ?, 'test', '2026-10-31T00:00:00Z')
        """,
        (
            key,
            run_id,
            page_uid,
            "default",
            status,
            text,
            190.0,
            "H",
            json.dumps([100.0, 100.0, 128.0, 112.0]),
            json.dumps(association) if association else None,
            reason,
            json.dumps(evidence or {}),
        ),
    )
    db.conn.commit()


@pytest.fixture
def seeded(tmp_path):
    cfg = Config(data_dir=tmp_path / "data")
    cfg.ensure_dirs()
    db = Database(cfg.db_path)
    db.init_schema()
    source_root = tmp_path / "src"
    source_root.mkdir(parents=True, exist_ok=True)
    source_bytes = b"seeded source bytes for wp4a"
    (source_root / "A.pdf").write_bytes(source_bytes)
    import hashlib

    source_sha = hashlib.sha256(source_bytes).hexdigest()
    run_id, pages = seed_run(
        db,
        [
            {
                "rel_path": "A.pdf",
                "sha": source_sha,
                "width": 842.0,
                "height": 595.0,
                "spans": [
                    span("190", 100, 100, 128, 112, size=10.0, line_no=0, span_no=0),
                    span("HEB160", 60, 140, 88, 152, size=12.0, line_no=1, span_no=0),
                    span("UPN200", 160, 140, 188, 152, size=12.0, line_no=2, span_no=0),
                    span("U1", 80, 180, 92, 192, size=14.0, line_no=3, span_no=0),
                ],
            }
        ],
        run_id="run-wp4a",
        source_root=str(source_root),
    )
    _insert_annotation(
        db,
        run_id=run_id,
        page_uid=pages["A.pdf"],
        key="ann-1",
        association={
            "status": "ambiguous",
            "kind": "member_profile_designation",
            "marks": ["HEB160", "UPN200"],
            "reason": "more than one structural-profile designation",
        },
    )
    return cfg, db, run_id, pages["A.pdf"]


class FakeProvider:
    kind = "scripted_fixture"
    name = "fake"
    is_live = False
    is_local = True
    requires_authorization = False

    def __init__(self, text: str | None = None, *, meta: dict | None = None):
        self.text = text
        self.calls = 0
        self.meta = meta or {}

    def provenance(self) -> dict:
        return {
            "provider": "scripted_fixture",
            "model": "fake-local",
            "model_version": "test",
            "model_id": "fake-local",
            "revision": "test",
            "quantization": "Q4",
            "runtime_build": "b12017",
            "model_sha256": "a" * 64,
            "mmproj_sha256": "b" * 64,
            "adapter_version": "1.0.0",
        }

    def analyze(self, request: VisionRequest) -> VisionResponse:
        self.calls += 1
        if self.text is None:
            raise AssertionError("provider must not be called")
        return VisionResponse(
            ok=True,
            transport_status="ok",
            text=self.text,
            provider=self.kind,
            model="fake-local",
            latency_ms=1,
            usage=VisionUsage(images=len(request.images)),
        )

    def close(self) -> None:
        self.meta["closed"] = True


def _selection(candidate_id: str = "candidate_A", confidence: float = 0.9) -> str:
    return json.dumps(
        {
            "selected_candidate_id": candidate_id,
            "relationship": "dimension_to_element",
            "abstain": False,
            "confidence": confidence,
            "explanation": "the printed profile is beside the dimension",
        }
    )


def _fake_crop(monkeypatch):
    def _render(task, *, run_source_root, output_dir):
        image = ImageInput(
            media_type="image/png",
            data=b"\x89PNG\r\n\x1a\nfake",
            label="fake",
            page_uid=task.page_uid,
        )
        return image, "c" * 64, str(Path(output_dir) / "fake.png")

    monkeypatch.setattr("bim_engine.vlm_assist._render_task_crop", _render)


# ---------------------------------------------------------------------------
# Selection and contract
# ---------------------------------------------------------------------------


def test_plan_is_bounded_and_builds_candidates_from_native_text(seeded):
    _, db, run_id, page_uid = seeded
    plan = plan_vlm_tasks(db, run_id, max_tasks=20, per_page=1, verify_sources=False)
    assert len(plan.tasks) == 1
    task = plan.tasks[0]
    assert task.page_uid == page_uid
    assert task.annotation_status == "ambiguous"
    identifiers = [c.identifier for c in task.candidates]
    assert "HEB160" in identifiers and "UPN200" in identifiers
    assert "190" not in identifiers
    assert plan.eligibility["eligible_annotations"] == 1
    assert plan.eligibility["with_candidates"] == 1


def test_plan_respects_run_cap_and_counts_excluded(seeded):
    _, db, run_id, page_uid = seeded
    for i in range(3):
        _insert_annotation(
            db, run_id=run_id, page_uid=page_uid, key=f"ann-{i + 2}"
        )
    plan = plan_vlm_tasks(db, run_id, max_tasks=2, per_page=10, verify_sources=False)
    assert len(plan.tasks) == 2
    assert plan.eligibility["excluded_run_cap"] == 2


def test_plan_is_benefit_aware_and_marks_advisory_only(seeded):
    """WP4B: selection is scored, and no task is called verifiable without one."""
    _, db, run_id, page_uid = seeded
    _insert_annotation(
        db,
        run_id=run_id,
        page_uid=page_uid,
        key="ann-refused",
        status="refused",
        reason="no scale-consistent dimension line",
    )
    plan = plan_vlm_tasks(db, run_id, max_tasks=1, per_page=10, verify_sources=False)
    assert len(plan.tasks) == 1
    # The ambiguous question has partial measurement geometry and outranks the
    # refused one deterministically; the model never supplies this order.
    assert plan.tasks[0].annotation_status == "ambiguous"
    priority = plan.tasks[0].priority
    assert priority["verification_class"] == "advisory_only_no_verifier"
    assert priority["score"] >= 1
    assert priority["components"]
    assert plan.eligibility["priority"]["ordering"] == (
        "verification_path,score,page,y,x,annotation_key"
    )
    assert plan.eligibility["priority"]["advisory_only"] == 2
    assert plan.eligibility["priority"]["with_deterministic_verification_path"] == 0
    assert plan.eligibility["excluded_run_cap"] == 1


def test_priority_prefers_an_existing_admitted_subject(seeded):
    """A candidate already admitted as a subject is a higher-value question."""
    _, db, run_id, page_uid = seeded
    _insert_annotation(
        db, run_id=run_id, page_uid=page_uid, key="ann-refused", status="refused"
    )
    # A supported annotation on the same page already binds U1 as a subject.
    _insert_annotation(
        db,
        run_id=run_id,
        page_uid=page_uid,
        key="ann-supported",
        status="supported",
        evidence={
            "mark_association": {
                "status": "associated",
                "kind": "printed_element_mark",
                "mark": "U1",
            }
        },
    )
    plan = plan_vlm_tasks(db, run_id, max_tasks=1, per_page=10, verify_sources=False)
    assert len(plan.tasks) == 1
    priority = plan.tasks[0].priority
    assert "existing_subject_identifier:+3" in priority["components"]
    assert "U1" in priority["existing_subject_identifiers"]


def test_cover_page_with_no_unresolved_association_is_never_asked(seeded):
    """A title/cover page has no unresolved dimension association → zero tasks."""
    cfg, db, run_id, page_uid = seeded
    db.conn.execute("DELETE FROM dimension_annotations WHERE run_id = ?", (run_id,))
    db.conn.commit()
    plan = plan_vlm_tasks(db, run_id, verify_sources=False)
    assert plan.tasks == []
    assert plan.eligibility["eligible_annotations"] == 0
    provider = FakeProvider(None)
    report = run_vlm_assist(db, cfg, run_id, provider=provider, verify_sources=False)
    assert report.status == "not_applicable"
    assert report.coverage["model_calls"] == 0
    assert provider.calls == 0


def test_prompt_contains_allowlist_and_schema_has_no_free_form_id(seeded):
    _, db, run_id, _ = seeded
    task = plan_vlm_tasks(db, run_id, verify_sources=False).tasks[0]
    request = build_request(task, ImageInput("image/png", b"x", "crop", task.page_uid), nonce="n")
    assert "candidate_A" in request.user_prompt
    assert "HEB160" in request.user_prompt
    schema = response_schema(task)
    assert schema["properties"]["selected_candidate_id"]["enum"][-1] == ABSTAIN
    assert schema["additionalProperties"] is False


def test_parse_accepts_strict_selection(seeded):
    _, db, run_id, _ = seeded
    task = plan_vlm_tasks(db, run_id, verify_sources=False).tasks[0]
    selection = parse_selection(_selection(), task)
    assert selection.selected_candidate_id == "candidate_A"
    assert selection.abstain is False


@pytest.mark.parametrize(
    "payload,code",
    [
        ("not json", "unparseable"),
        (json.dumps({"selected_candidate_id": "candidate_Z", "relationship": "dimension_to_element", "abstain": False, "confidence": 0.9, "explanation": "x"}), "candidate_not_allowed"),
        (json.dumps({"selected_candidate_id": "candidate_A", "relationship": "dimension_to_element", "abstain": True, "confidence": 0.9, "explanation": "x"}), "abstain_inconsistent"),
        (json.dumps({"selected_candidate_id": ABSTAIN, "relationship": "none", "abstain": False, "confidence": 0.9, "explanation": "x"}), "abstain_inconsistent"),
        (json.dumps({"selected_candidate_id": "candidate_A", "relationship": "dimension_to_element", "abstain": False, "confidence": 95, "explanation": "x"}), "confidence_out_of_range"),
        (json.dumps({"selected_candidate_id": "candidate_A", "relationship": "consistent", "abstain": False, "confidence": 0.9, "explanation": "x"}), "schema_invalid"),
        (json.dumps({"selected_candidate_id": "candidate_A", "relationship": "dimension_to_element", "abstain": False, "confidence": 0.9, "explanation": "the dimension belongs to UPN200"}), "explanation_selection_mismatch"),
        (json.dumps({"selected_candidate_id": "candidate_A", "relationship": "dimension_to_element", "abstain": False, "confidence": 0.9, "explanation": "HEB160 is the member and UPN200 is different"}), "explanation_selection_ambiguous"),
    ],
)
def test_parse_refuses_unsafe_or_contradictory_answers(seeded, payload, code):
    _, db, run_id, _ = seeded
    task = plan_vlm_tasks(db, run_id, verify_sources=False).tasks[0]
    with pytest.raises(VlmParseError) as exc:
        parse_selection(payload, task)
    assert exc.value.code == code


# ---------------------------------------------------------------------------
# Advisory authority
# ---------------------------------------------------------------------------


def _counts(db: Database) -> tuple[int, int]:
    comparisons = db.conn.execute("SELECT COUNT(*) FROM visual_comparisons").fetchone()[0]
    findings = db.conn.execute("SELECT COUNT(*) FROM visual_findings").fetchone()[0]
    return int(comparisons), int(findings)


def test_model_selection_is_advisory_and_creates_no_engineering_result(seeded, monkeypatch):
    cfg, db, run_id, _ = seeded
    _fake_crop(monkeypatch)
    before = _counts(db)
    provider = FakeProvider(_selection("candidate_A"))
    report = run_vlm_assist(db, cfg, run_id, provider=provider)
    assert report.status == "completed"
    assert report.coverage["executed"] == 1
    assert report.coverage["visual_candidates"] == 1
    assert report.coverage["engineering_admitted"] == 0
    assert report.coverage["comparisons_created"] == 0
    assert report.coverage["findings_created"] == 0
    assert _counts(db) == before
    outcome = report.tasks[0]
    assert outcome.validation is not None
    assert outcome.validation.status == "visual_candidate_not_verified"
    assert outcome.validation.to_dict()["label_is"] == "TILLAGA — EKKI VERKFRÆÐILEGA STAÐFEST"


@pytest.mark.parametrize("candidate", ["candidate_A", "candidate_B", "candidate_C"])
def test_adversarial_false_association_is_never_admitted(seeded, monkeypatch, candidate):
    """A model answer on a refused/ambiguous association is always advisory."""
    cfg, db, run_id, _ = seeded
    _fake_crop(monkeypatch)
    before = _counts(db)
    provider = FakeProvider(_selection(candidate))
    report = run_vlm_assist(db, cfg, run_id, provider=provider)
    assert report.status == "completed"
    assert report.coverage["engineering_admitted"] == 0
    assert _counts(db) == before
    validation = report.tasks[0].validation
    assert validation is not None
    assert validation.status == "visual_candidate_not_verified"
    assert validation.reason_code in {
        "no_deterministic_binding_for_this_annotation",
        "deterministic_association_exists_elsewhere_on_page",
    }


def test_abstention_is_recorded_without_creating_anything(seeded, monkeypatch):
    cfg, db, run_id, _ = seeded
    _fake_crop(monkeypatch)
    before = _counts(db)
    payload = json.dumps(
        {
            "selected_candidate_id": ABSTAIN,
            "relationship": "none",
            "abstain": True,
            "confidence": 0.4,
            "explanation": "two designations are visible; no single member can be selected",
        }
    )
    report = run_vlm_assist(db, cfg, run_id, provider=FakeProvider(payload))
    assert report.coverage["abstained"] == 1
    assert report.coverage["visual_candidates"] == 0
    assert _counts(db) == before


def test_malformed_model_output_is_refused_not_coerced(seeded, monkeypatch):
    cfg, db, run_id, _ = seeded
    _fake_crop(monkeypatch)
    report = run_vlm_assist(db, cfg, run_id, provider=FakeProvider("I think it is HEB160."))
    assert report.status == "partial"
    assert report.coverage["failed"] == 0
    assert report.coverage["refused_responses"] == 1
    assert report.coverage["visual_candidates"] == 0
    assert any(l["code"].startswith("response_") for l in report.limitations)


def test_validate_selection_never_confirms_an_ambiguous_annotation(seeded):
    _, db, run_id, _ = seeded
    task = plan_vlm_tasks(db, run_id, verify_sources=False).tasks[0]
    selection = VlmSelection(
        selected_candidate_id="candidate_A",
        abstain=False,
        confidence=0.99,
        explanation="visible",
        relationship="dimension_to_element",
    )
    decision = validate_selection(db, task, selection)
    assert decision.status == "visual_candidate_not_verified"
    assert decision.engineering_admitted is False
    assert decision.comparison_created is False
    assert decision.finding_created is False


# ---------------------------------------------------------------------------
# Cache and run control
# ---------------------------------------------------------------------------


def test_repeat_run_reuses_cached_report_without_model_calls(seeded, monkeypatch):
    cfg, db, run_id, _ = seeded
    _fake_crop(monkeypatch)
    first_provider = FakeProvider(_selection())
    first = run_vlm_assist(db, cfg, run_id, provider=first_provider)
    assert first_provider.calls == 1
    second_provider = FakeProvider(None)  # raises if called
    second = run_vlm_assist(db, cfg, run_id, provider=second_provider)
    assert second.cached is True
    assert second.report_key == first.report_key
    assert second_provider.calls == 0
    assert second.coverage["executed"] == 1


def test_changed_source_invalidates_cache_and_is_not_sent(seeded, monkeypatch):
    cfg, db, run_id, page_uid = seeded
    _fake_crop(monkeypatch)
    first = run_vlm_assist(db, cfg, run_id, provider=FakeProvider(_selection()), verify_sources=False)
    assert first.status == "completed"
    # The source bytes now disagree with the indexed file: the task is excluded,
    # never sent with unverified bytes.
    (cfg.data_dir.parent / "src" / "A.pdf").write_bytes(b"changed source bytes")
    second = run_vlm_assist(db, cfg, run_id, provider=FakeProvider(None), verify_sources=True)
    assert second.status != "completed" or second.coverage["planned"] == 0
    assert second.coverage["planned"] == 0
    assert any(l["code"] == "source_unverified" for l in second.limitations)


def test_pause_gate_stops_before_dispatch(seeded, monkeypatch):
    cfg, db, run_id, _ = seeded
    _fake_crop(monkeypatch)
    provider = FakeProvider(_selection())
    report = run_vlm_assist(
        db, cfg, run_id, provider=provider, pause_check=lambda: True
    )
    assert report.status == "paused"
    assert provider.calls == 0
    assert report.coverage["executed"] == 0


# ---------------------------------------------------------------------------
# Local adapter contract
# ---------------------------------------------------------------------------


class FakeServer:
    def __init__(self, tmp_path: Path):
        self.assets = SimpleNamespace(
            model_id="qwen3-vl-2b-test",
            revision="rev",
            quantization="Q4_K_M",
            provenance=lambda: {
                "provider": "llama_cpp_local",
                "model_id": "qwen3-vl-2b-test",
                "revision": "rev",
                "quantization": "Q4_K_M",
            },
        )
        self.ctx_size = 8192
        self.threads = 8
        self.gpu_layers = 0
        self.image_max_tokens = 1024
        self.load_ms = 10
        self.log_path = tmp_path / "log.txt"
        self.pid = None
        self.started = 0
        self.stopped = 0

    def start(self):
        self.started += 1

    def stop(self):
        self.stopped += 1

    @property
    def base_url(self):
        return "http://127.0.0.1:18081"


def _request() -> VisionRequest:
    return VisionRequest(
        task_kind="candidate_selection",
        request_fingerprint="fp",
        prompt_version="1",
        response_schema_version="1",
        system_prompt="sys",
        user_prompt="choose",
        images=[ImageInput("image/png", b"png", "crop", "p")],
        context={"response_json_schema": {"type": "object"}},
        max_output_tokens=100,
        timeout_s=5,
    )


def test_local_provider_is_local_and_not_live(tmp_path):
    provider = LocalLlamaCppProvider(FakeServer(tmp_path), post_json=lambda *a: {})
    assert provider.is_local is True
    assert provider.is_live is False
    assert provider.requires_authorization is False
    assert provider.kind == "llama_cpp_local"


def test_local_provider_uses_loopback_and_data_uri(tmp_path):
    seen: dict = {}

    def fake_post(url, body, timeout):
        seen["url"] = url
        seen["body"] = body
        return {
            "choices": [{"message": {"content": "{\"ok\":true}"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12},
        }

    provider = LocalLlamaCppProvider(FakeServer(tmp_path), post_json=fake_post)
    response = provider.analyze(_request())
    assert response.ok and response.text == '{"ok":true}'
    assert seen["url"].startswith("http://127.0.0.1:")
    images = [part for part in seen["body"]["messages"][1]["content"] if part["type"] == "image_url"]
    assert images and images[0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert seen["body"]["response_format"]["type"] == "json_schema"
    provider.close()
    assert provider.server.stopped == 1


def test_local_provider_refuses_when_cancelled(tmp_path):
    provider = LocalLlamaCppProvider(
        FakeServer(tmp_path), cancel=lambda: True, post_json=lambda *a: {}
    )
    response = provider.analyze(_request())
    assert not response.ok
    assert response.transport_status == "refused"
    assert provider.server.started == 0


def test_status_refuses_a_frozen_build(tmp_path, monkeypatch):
    cfg = Config(data_dir=tmp_path, local_vlm_enabled=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    status = local_vlm_status(cfg)
    assert status["available"] is False
    assert status["reason"].startswith("frozen_build_not_packaged")


def test_manifest_hash_mismatch_is_refused(tmp_path):
    model = tmp_path / "m.gguf"
    mmproj = tmp_path / "mm.gguf"
    server = tmp_path / "llama-server.exe"
    for path, data in ((model, b"model"), (mmproj, b"mm"), (server, b"exe")):
        path.write_bytes(data)
    manifest = {
        "manifest_version": "1.0.0",
        "model_id": "m",
        "revision": "r",
        "quantization": "Q4",
        "model_path": "m.gguf",
        "model_bytes": 5,
        "model_sha256": "0" * 64,
        "mmproj_path": "mm.gguf",
        "mmproj_bytes": 2,
        "mmproj_sha256": "0" * 64,
        "runtime_build": "b12017",
        "llama_server_path": "llama-server.exe",
        "llama_server_bytes": 3,
        "llama_server_sha256": "0" * 64,
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(LocalVlmUnavailable) as exc:
        load_local_vlm_assets(tmp_path / "manifest.json")
    assert exc.value.code in {"model_sha256_mismatch", "mmproj_sha256_mismatch", "llama_server_sha256_mismatch"}
