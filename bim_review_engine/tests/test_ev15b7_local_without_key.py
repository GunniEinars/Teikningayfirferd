"""EV-15B-7: the full local review does not depend on an AI key.

The owner requirement: the application runs every analysis service it has on its
own, and an external AI model is a separate, optional addition that uses a key
only with a content-bound authorisation. These tests prove three things without
any network: the local analysis modules do not even import a provider; a key that
is present but not authorised changes nothing in the V2 engineering step; and the
service-status probe does not read the key.
"""

from __future__ import annotations

import json
import subprocess
import sys

from tests._v2_realistic_fixture import project_realistic_conflict
from tests.test_v2_live_desktop import _run_bridge

LOCAL_MODULES = (
    "bim_engine.indexing",
    "bim_engine.detection",
    "bim_engine.analysis_coverage",
    "bim_engine.ocr_integration",
    "bim_engine.offline_review",
    "bim_engine.adaptive_analysis",
    "bim_engine.services_status",
    # EV-15B-8: the rest of the local product surface (assistant, project metadata,
    # whole-set review, comparisons, raster dimension apparatus, bulk review).
    "bim_engine.review_assistant",
    "bim_engine.project_metadata",
    "bim_engine.drawing_set_review",
    "bim_engine.native_dimension_comparison",
    "bim_engine.raster_dimensions",
    "bim_engine.bulk_review",
    "bim_engine.review_carry",
)
# Not listed: ``review_contract`` / ``report_pdf`` / ``storage`` import provider modules
# for types and constants (they render what an AI run recorded); importing is not
# calling. Their no-key behaviour is proven by the parity test below and by the
# unchanged credential-free bridge.


def test_local_analysis_modules_import_no_provider():
    code = (
        "import sys, json\n"
        + "".join(f"import {m}\n" for m in LOCAL_MODULES)
        + "bad = [m for m in sys.modules if m.startswith('bim_engine') and "
        "any(k in m for k in ('deepseek', 'vision', 'provider', 'v2_live'))]\n"
        "print(json.dumps(bad))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={**__import__("os").environ, "DEEPSEEK_API_KEY": "sk-test-not-used-offline"},
    )
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout.strip().splitlines()[-1]) == []


def test_services_status_ignores_the_key(monkeypatch, tmp_path):
    from bim_engine.config import Config
    from bim_engine.services_status import build_services_status

    cfg = Config(data_dir=tmp_path / "data")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    without = build_services_status(cfg)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-not-used-offline")
    with_key = build_services_status(cfg)
    assert [(s["key"], s["available"]) for s in without["services"]] == [
        (s["key"], s["available"]) for s in with_key["services"]
    ]


def _step_signature(data: dict) -> dict:
    return {
        "analysis_mode": data.get("analysis_mode"),
        "provider_live": data.get("provider_live"),
        "live_requests": data.get("live_requests", 0),
        "findings": data.get("findings"),
    }


def test_key_present_without_consent_equals_no_key(tmp_path):
    results = {}
    for label, with_key in (("no_key", False), ("key_no_consent", True)):
        project = project_realistic_conflict(tmp_path / label)
        try:
            out = _run_bridge(project, tmp_path / label, consent=None, api_key=with_key)
            assert out["ok"] is True, out
            results[label] = _step_signature(out["data"])
        finally:
            project.db.close()
    assert results["key_no_consent"] == results["no_key"]
    assert not results["key_no_consent"]["provider_live"]
    assert not results["key_no_consent"]["live_requests"]
