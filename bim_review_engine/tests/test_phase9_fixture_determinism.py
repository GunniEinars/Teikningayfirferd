"""Gate-0 G0-3 regression - synthetic fixture byte-reproducibility."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

ENGINE = Path(__file__).resolve().parents[1]


def _run(code: str) -> str:
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=str(ENGINE), capture_output=True, text=True,
    )
    assert result.returncode == 0, f"subprocess failed:\n{result.stderr}"
    return result.stdout.strip()


_DRAWING = """
import hashlib, tempfile
from pathlib import Path
from tests._pdf_fixture import drawing_pdf
with tempfile.TemporaryDirectory() as t:
    p = Path(t) / "sheet.pdf"
    drawing_pdf(p, number="90071-AR-902-30000-1-00-A41",
                dimensions=((297.0, "7200"), (537.0, "5400")), deterministic=True)
    print(hashlib.sha256(p.read_bytes()).hexdigest())
"""

_SCAN = """
import hashlib, tempfile
from pathlib import Path
from tests._pdf_fixture import drawing_pdf
from tests._v2_phase6_fixtures import scanned_from
with tempfile.TemporaryDirectory() as t:
    p = Path(t) / "scan.pdf"
    scanned_from(lambda q: drawing_pdf(q, number="90071-VS-902-30200-1-00-A41",
                                        dimensions=((297.0, "9500"),), deterministic=True),
                 p, deterministic=True)
    print(hashlib.sha256(p.read_bytes()).hexdigest())
"""

_PDFGEN = """
import hashlib, tempfile
from pathlib import Path
from tests._pdfgen import make_pdf
with tempfile.TemporaryDirectory() as t:
    p = Path(t) / "labels.pdf"
    make_pdf(p, [{"text": "7200", "fontsize": 12, "x": 100, "y": 300},
                 {"text": "7000", "fontsize": 12, "x": 104, "y": 312}], deterministic=True)
    print(hashlib.sha256(p.read_bytes()).hexdigest())
"""

_DEFAULT_SAVE = """
import hashlib, tempfile
import fitz
from pathlib import Path
with tempfile.TemporaryDirectory() as t:
    p = Path(t) / "x.pdf"
    d = fitz.open(); pg = d.new_page(width=595, height=842)
    pg.insert_text((30, 50), "hello", fontsize=12)
    d.save(str(p)); d.close()
    print(hashlib.sha256(p.read_bytes()).hexdigest())
"""

_FINGERPRINT = """
import tempfile
from pathlib import Path
from bim_engine.drawing_model import build_collection_model
from bim_engine.orchestrator import build_evidence_snapshot
from bim_engine.v2_dev_runtime import pilot_content_fingerprint
from tests._v2_pilot_fixture import source_pdf_sha256
from tests._v2_phase9_qualification import build_qualification_collection
with tempfile.TemporaryDirectory() as t:
    root = Path(t)
    c = build_qualification_collection(root)
    try:
        snap = build_evidence_snapshot(c.db, c.run_id,
                                       collection=build_collection_model(c.db, c.run_id))
        print(pilot_content_fingerprint(snap))
        print(source_pdf_sha256(root / "phase9_qualification"))
    finally:
        c.db.close()
"""


def _two_runs(code: str) -> tuple[str, str]:
    return _run(code), _run(code)


@pytest.mark.parametrize("code", [_DRAWING, _SCAN, _PDFGEN], ids=["drawing", "scan", "pdfgen"])
def test_synthetic_pdf_is_byte_reproducible_across_processes(code):
    first, second = _two_runs(code)
    assert first == second, (
        "identical synthetic content must produce identical bytes across separate "
        f"processes; got {first} vs {second}"
    )


def test_default_save_is_not_reproducible():
    """Documents the defect the deterministic save corrects (a genuine regression)."""
    first = _run(_DEFAULT_SAVE)
    time.sleep(1.1)
    second = _run(_DEFAULT_SAVE)
    assert first != second, (
        "the default PyMuPDF save is expected to be non-reproducible (time-seeded "
        "random /ID)"
    )


def test_collection_content_fingerprint_is_stable_across_processes():
    first, second = _two_runs(_FINGERPRINT)
    assert first == second, (
        "the collection content fingerprint and per-PDF SHA-256 must be identical "
        f"across separate processes; got:\n{first}\n---\n{second}"
    )


def test_deterministic_pdf_opens_renders_and_has_no_id(tmp_path):
    import fitz
    from tests._pdf_fixture import drawing_pdf

    path = drawing_pdf(
        tmp_path / "sheet.pdf", number="90071-AR-902-30000-1-00-A41",
        dimensions=((297.0, "7200"),), deterministic=True,
    )
    raw = path.read_bytes()
    assert b"/ID" not in raw, "the deterministic save must not write a trailer /ID"
    doc = fitz.open(str(path))
    try:
        assert doc.page_count == 1
        text = doc[0].get_text()
        assert "7200" in text and "90071-AR-902-30000-1-00-A41" in text
        pix = doc[0].get_pixmap()
        assert pix.width > 0 and pix.height > 0
    finally:
        doc.close()

_REQUEST_IDENTITY = """
import tempfile
from pathlib import Path
from bim_engine.drawing_model import build_collection_model
from bim_engine.cross_drawing import build_cross_drawing_graph
from bim_engine.specialist_planning import plan_specialist_work
from bim_engine.orchestrator import build_evidence_snapshot, run_from_plan
from bim_engine.v2_provider_boundary import plan_provider_dispatch
from bim_engine.vision import PROVIDER_SCRIPTED, VisionConfig
from tests._v2_phase9_qualification import build_qualification_collection
with tempfile.TemporaryDirectory() as t:
    c = build_qualification_collection(Path(t))
    try:
        col = build_collection_model(c.db, c.run_id)
        g = build_cross_drawing_graph(c.db, c.run_id)
        plan = plan_specialist_work(c.db, c.run_id, collection=col, graph=g)
        snap = build_evidence_snapshot(c.db, c.run_id, collection=col, graph=g)
        ex = run_from_plan(c.db, plan, collection=col, graph=g, snapshot=snap)
        vc = VisionConfig(provider=PROVIDER_SCRIPTED, model="v2-dev-mock-v1", authorized=False)
        b = plan_provider_dispatch(ex, vc)
        print(";".join(sorted(p.region_key for p in b.plans)))
    finally:
        c.db.close()
"""


def test_necessary_region_identity_is_stable_across_processes():
    first, second = _two_runs(_REQUEST_IDENTITY)
    assert first and first == second, (
        "the necessary REGION identity is source/content-scoped and must be stable "
        f"got:\n{first}\n---\n{second}"
    )

