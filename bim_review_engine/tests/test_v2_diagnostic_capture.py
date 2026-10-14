"""V2 pilot diagnostic capture — confidentiality, confinement and default-off.

The first live pilot retained no raw provider body. This module's tests prove the
bounded diagnostic capture is:

* **disabled by default** (no env var -> no capture);
* **confined** to an authorized synthetic root (an unauthorized directory fails
  closed before anything is written);
* **credential-free** (a secret injected into the response is redacted; the API
  key never appears; only image *hashes* are stored);
* **separate from canonical evidence** (it writes one JSON document and leaves the
  durable ledger and canonical evidence untouched);
* **adequate to diagnose a schema/parser failure** (it retains the exact response
  body that produced ``unusable_response``).

All offline: the deterministic instrumented mock is used, never a live provider.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from bim_engine.raw_response_store import RECORD_TYPE
from bim_engine.v2_dev_runtime import (
    ENV_V2_DEV,
    ENV_V2_SYNTHETIC_ROOTS,
    InstrumentedMockProvider,
    run_v2_dev_analysis,
)
from bim_engine.v2_diagnostic_capture import (
    DIAGNOSTIC_FILENAME,
    ENV_V2_PILOT_DIAGNOSTIC_DIR,
    PilotDiagnosticCapture,
    V2DiagnosticError,
    diagnostic_capture_from_env,
)
from tests._v2_pilot_fixture import project_deepseek_pilot

DEV = {ENV_V2_DEV: "1", ENV_V2_SYNTHETIC_ROOTS: tempfile.gettempdir()}

FAILURE_SHAPE = json.dumps(
    {"observations": [{"type": "dimension", "value": "9500",
                       "location": "grid A-B", "description": "under A-B"}]}
)


def test_capture_is_disabled_by_default():
    # Explicit env dicts: no diagnostic dir configured -> no capture.
    assert diagnostic_capture_from_env({}) is None
    assert diagnostic_capture_from_env(DEV) is None


def test_capture_refuses_without_a_synthetic_root(monkeypatch):
    env = {ENV_V2_PILOT_DIAGNOSTIC_DIR: tempfile.gettempdir()}
    with pytest.raises(V2DiagnosticError):
        diagnostic_capture_from_env(env)


def test_capture_refuses_a_non_synthetic_directory(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    authorized = tmp_path / "ok"
    authorized.mkdir()
    # Authorize only ``authorized``; a sibling is refused (fail closed).
    env = {
        ENV_V2_SYNTHETIC_ROOTS: str(authorized),
        ENV_V2_PILOT_DIAGNOSTIC_DIR: str(outside),
    }
    with pytest.raises(V2DiagnosticError):
        diagnostic_capture_from_env(env)


def test_capture_accepts_an_authorized_synthetic_directory(tmp_path):
    authorized = tmp_path / "ok"
    authorized.mkdir()
    env = {
        ENV_V2_SYNTHETIC_ROOTS: str(authorized),
        ENV_V2_PILOT_DIAGNOSTIC_DIR: str(authorized / "diag"),
    }
    capture = diagnostic_capture_from_env(env)
    assert isinstance(capture, PilotDiagnosticCapture)
    assert capture.count == 0


def test_capture_is_credential_free_and_provenance_complete(tmp_path, monkeypatch):
    secret = "sk-verysecretvalue-123456"
    monkeypatch.setenv("DEEPSEEK_API_KEY", secret)

    authorized = tmp_path / "root"
    authorized.mkdir()
    provider = InstrumentedMockProvider(
        responses={
            "native_evidence_incomplete": json.dumps(
                {"observations": [{"note": f"token {secret} leaked"}]}
            )
        }
    )
    env = {
        ENV_V2_DEV: "1",
        ENV_V2_SYNTHETIC_ROOTS: str(authorized) + "; " + tempfile.gettempdir(),
    }
    capture = PilotDiagnosticCapture(directory=authorized / "diag")
    project = project_deepseek_pilot(authorized)
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        env=env, diagnostic_capture=capture,
    )
    assert capture.count == 1

    document = capture.to_document()
    text = json.dumps(document, ensure_ascii=False)
    assert secret not in text
    assert "REDACTED" in text
    assert "contains_credentials" not in document  # no absolute claim
    assert "credential_redaction" in document

    record = document["records"][0]
    assert record["provider"]
    assert record["request_fingerprint"]
    assert record["prompt_version"]
    assert record["response_schema_version"]
    assert record["raw_response_text"]
    # Only image hashes are stored, never bytes.
    assert record["integrity"]["images"]
    for img in record["integrity"]["images"]:
        assert set(img) == {"label", "media_type", "sha256", "bytes"}
        assert "data" not in img


def test_capture_retains_the_failure_shape_for_diagnosis(tmp_path):
    authorized = tmp_path / "root"
    authorized.mkdir()
    provider = InstrumentedMockProvider(
        responses={"native_evidence_incomplete": FAILURE_SHAPE}
    )
    env = {
        ENV_V2_DEV: "1",
        ENV_V2_SYNTHETIC_ROOTS: str(authorized) + "; " + tempfile.gettempdir(),
    }
    capture = PilotDiagnosticCapture(directory=authorized / "diag")
    project = project_deepseek_pilot(authorized)
    run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        env=env, diagnostic_capture=capture,
    )
    saved = capture.save()
    assert Path(saved).name == DIAGNOSTIC_FILENAME
    assert Path(saved).parent == (authorized / "diag").resolve()
    loaded = json.loads(Path(saved).read_text(encoding="utf-8"))
    assert loaded["type"] != RECORD_TYPE  # its own diagnostic document type
    # The exact unusable body is retained so the failure is diagnosable offline.
    raw = loaded["records"][0]["raw_response_text"]
    assert "description" in raw and "location" in raw
    # ...and it is separate from canonical evidence: nothing was committed.
    rows = project.db.conn.execute(
        "SELECT COUNT(*) c FROM v2_requirement_results WHERE skill_id = "
        "'provider_visual_read' AND status = 'completed'"
    ).fetchone()
    assert rows["c"] == 0


def test_save_is_confined_to_the_capture_directory_even_with_a_path(tmp_path):
    authorized = tmp_path / "root"
    authorized.mkdir()
    capture = PilotDiagnosticCapture(directory=authorized / "diag")
    # An in-directory path is allowed...
    saved = capture.save(path=authorized / "diag" / "nested" / DIAGNOSTIC_FILENAME)
    assert saved.exists()
    # ...but an outside path is refused (confinement is a property of the class).
    outside = tmp_path / "outside" / "escaped.json"
    with pytest.raises(V2DiagnosticError):
        capture.save(path=outside)
    assert not outside.exists()


def test_auth_header_shapes_are_redacted_without_knowing_the_value():
    from bim_engine.redaction import REDACTED, redact_text

    # A non-Bearer scheme, an x-api-key header and an api_key assignment, all with
    # an opaque value that no token regex could recognise by shape.
    opaque = "Zx9Qw8Er7Ty6Ui5Op4"
    for sample in (
        f"Authorization: ApiKey {opaque}",
        f"x-api-key: {opaque}",
        f"api_key={opaque}",
        f"apikey {opaque}",
    ):
        out = redact_text(sample, secrets=[])
        assert opaque not in out, sample
        assert REDACTED in out, sample


def test_capture_fault_never_alters_the_analysis(tmp_path):
    """A diagnostic recorder that raises must not abort a paid dispatch: the
    reading is still validated and committed."""

    class _ExplodingCapture:
        def record(self, request, response):  # noqa: D401
            raise RuntimeError("diagnostic recorder failed")

    authorized = tmp_path / "root"
    authorized.mkdir()
    body = json.dumps({
        "observations": [{
            "observation_type": "dimension", "text_seen": "9500",
            "image_x": 300, "image_y": 700, "evidence_text": "9500 mm under A-B",
        }]
    })
    provider = InstrumentedMockProvider(
        responses={"native_evidence_incomplete": body}
    )
    env = {
        ENV_V2_DEV: "1",
        ENV_V2_SYNTHETIC_ROOTS: str(authorized) + "; " + tempfile.gettempdir(),
    }
    project = project_deepseek_pilot(authorized)
    report = run_v2_dev_analysis(
        project.db, project.config, project.run_id, provider=provider,
        env=env, diagnostic_capture=_ExplodingCapture(),
    )
    assert report.provider_outcomes.get("dispatched") == 1
    rows = project.db.conn.execute(
        "SELECT COUNT(*) c FROM v2_requirement_results WHERE skill_id = "
        "'provider_visual_read' AND status = 'completed'"
    ).fetchone()
    assert rows["c"] == 1
