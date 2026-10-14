"""Synthetic DeepSeek-pilot collection and exact ground truth (no client data).

This is the fixture for the **first live DeepSeek synthetic pilot**. It is a
small, genuinely synthetic collection (real PyMuPDF drawings driven through the
production extract → index path) deliberately built to exercise the orchestration
decisions the pilot must validate:

* **A genuine dimensional conflict that is natively readable** (``GRID A-B``
  7200 vs 7500 across two related sheets) — the engine must surface it without any
  provider call.
* **A correct/equivalent dimension that must NOT become a false finding**
  (``GRID B-C`` 5400 on both sheets).
* **An ambiguous / partially unreadable sheet** — a scanned (raster-only,
  image-only) sheet with no native text layer: a genuine, must-keep-open native
  evidence gap that requires exactly one visual inspection. (This is an
  unreadable-page evidence gap, not a planted conflict that exists only in pixels;
  a *visual-only conflict* is covered separately by
  ``tests._v2_phase6_fixtures.project_visual_only_conflict``.)
* **A cross-sheet relationship** — the two readable sheets are explicitly related,
  so the deterministic comparison has a legitimate edge.
* **A native-sufficient case and a genuinely visual-only case** in the same
  collection — the natively-readable conflict is resolved with no provider call,
  while the scanned sheet is the genuinely visual-only case — so the pilot can
  confirm the engine authorizes only the read that native evidence cannot answer.

The planted ground truth names the exact sheets, elements, measurements and the
expected necessary-inspection count. Nothing here is derived from a real drawing;
the sheets are generated line/scanned test content.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from bim_engine.v2_qualification import GroundTruthCase, GroundTruthDiscrepancy
from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests._v2_phase6_fixtures import scanned_from

# Grid band centres on the default axis layout: A-B => 297pt, B-C => 537pt.
AB = 297.0
BC = 537.0
PID = "90071"


def ident(sheet: str, *, discipline: str = "AR", rev: str = "A41") -> str:
    return f"{PID}-{discipline}-902-{sheet}-1-00-{rev}"


@dataclass(frozen=True)
class PilotProject:
    name: str
    db: object
    config: object
    run_id: str
    mapping: dict
    truth: GroundTruthCase
    notes: str = ""

    @property
    def expected_necessary_regions(self) -> int:
        return self.truth.expected_necessary_follow_ups


def project_deepseek_pilot(tmp_path: Path) -> PilotProject:
    """The pilot collection: native conflict + equivalent band + scanned sheet."""
    a = ident("30000")
    b = ident("30100", discipline="ST")
    c = ident("30200", discipline="VS")
    pdfs = {
        "plan-a.pdf": lambda p: drawing_pdf(
            p, number=a, dimensions=((AB, "7200"), (BC, "5400"))
        ),
        "burd-b.pdf": lambda p: drawing_pdf(
            p, number=b, dimensions=((AB, "7500"), (BC, "5400"))
        ),
        # Scanned sheet: the drawing exists only as raster pixels (no native text
        # layer), so it is a genuine, must-keep-open native evidence gap.
        "scan-c.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(q, number=c, dimensions=((AB, "9500"),)), p
        ),
    }
    truth = GroundTruthCase(
        name="deepseek_pilot",
        discrepancies=(GroundTruthDiscrepancy("GRID A-B", a, b, ("7200", "7500")),),
        non_discrepancy_elements=("GRID B-C",),
        unreadable_pages=1,
        expected_open_origins=("native_evidence_incomplete",),
        expected_necessary_follow_ups=1,
    )
    root = tmp_path / "deepseek_pilot"
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, mapping = run_pdf_run(
        root, pdfs, edges=(("plan-a.pdf", "burd-b.pdf"),)
    )
    return PilotProject(
        name="deepseek_pilot",
        db=db,
        config=cfg,
        run_id=run_id,
        mapping=mapping,
        truth=truth,
        notes="native conflict + equivalent band + one genuinely unreadable sheet",
    )


def source_pdf_sha256(root: Path) -> dict[str, str]:
    """SHA-256 of every source PDF in the collection (sorted, rel-path keyed).

    The manifest records these so the operator can verify the *exact* synthetic
    content the live pilot is authorized to read.
    """
    src = Path(root) / "src"
    out: dict[str, str] = {}
    for path in sorted(src.glob("*.pdf")):
        out[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


__all__ = [
    "AB",
    "BC",
    "PID",
    "ident",
    "PilotProject",
    "project_deepseek_pilot",
    "source_pdf_sha256",
]
