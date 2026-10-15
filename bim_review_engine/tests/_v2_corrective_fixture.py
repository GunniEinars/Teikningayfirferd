"""Corrective action §6 — a model-dependent engineering discrepancy fixture.

The live qualification contained no planted discrepancy that *required* visual
model evidence, so it could not demonstrate model-assisted engineering-discrepancy
accuracy. This fixture plants exactly such a case:

* ``native-a.pdf`` — natively readable; ``GRID A-B`` = 9400 (native text), with a
  matching control band ``GRID B-C`` = 5000.
* ``scan-b.pdf`` — raster-only (no native text layer); its ``GRID A-B`` = 9700 and
  ``GRID B-C`` = 5000 exist **only in pixels**, alongside unrelated nearby grid
  labels (``1`` and ``A``) that must not be confused with the dimension.
* the two sheets are explicitly related (a cross-drawing edge).

The planted conflict (``GRID A-B`` 9400 vs 9700) is therefore undetectable by
native PDF text extraction alone. A correctly validated *localized* read of the
scan supplies the second side of the comparison; the deterministic comparison
function the ``dimension_consistency`` skill itself calls
(:func:`bim_engine.skill_dimension.compare_dimension_pairs`) then reports the
discrepancy. The control band (equal B-C) must not fire, and the nearby labels
must not be mis-associated.

**Scope / limitation (honest, confirmed by independent review).** This fixture
exercises the *comparison layer*. The V2 ``dimension_consistency`` skill currently
gathers only **native** dimensions from the canonical model (``drawing.dimensions``,
populated by ``extract_native_dimensions``); there is no production bridge that
converts a trusted localized visual observation into a ``DimensionObservation`` and
feeds it to that skill. Wiring such a bridge is therefore a **remaining
integration step** (see ARCHITECTURE_V2 §M.6 and the corrective-action report);
this fixture must not be read as proving the discrepancy is reachable through the
production skill.

Everything here is synthetic; the collection is fully content-bound so it can be
named by a future, separately authorized manifest.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from bim_engine.constants import (
    DIM_BASIS_MODEL_LOCALIZED,
    VALID_SHORT_LABEL_SUPPORTED,
)
from bim_engine.skill_dimension import (
    DimensionObservation,
    compare_dimension_pairs,
    extract_native_dimensions,
)
from tests._pdf_fixture import drawing_pdf, run_pdf_run
from tests._v2_phase6_fixtures import scanned_from

AB = 297.0
BC = 537.0
PID = "90071"

#: The planted ground truth (declared before any analysis runs).
PLANTED_CONFLICT = {
    "element": "GRID A-B",
    "values": ("9400", "9700"),
    "native_page": "native-a.pdf",
    "raster_page": "scan-b.pdf",
}
CONTROL_BAND = {"element": "GRID B-C", "value": "5000"}
UNRELATED_NEARBY_LABELS = ("1", "A")


def ident(sheet: str, *, discipline: str = "AR", rev: str = "A41") -> str:
    return f"{PID}-{discipline}-902-{sheet}-1-00-{rev}"


@dataclass
class CorrectiveProject:
    db: object
    config: object
    run_id: str
    mapping: dict
    native_page_uid: str
    raster_page_uid: str
    notes: str = ""

    @property
    def related_pairs(self):
        return {frozenset((self.native_page_uid, self.raster_page_uid))}


def project_model_dependent_conflict(tmp_path: Path) -> CorrectiveProject:
    native = ident("50000")
    raster = ident("50100", discipline="ST")
    pdfs = {
        "native-a.pdf": lambda p: drawing_pdf(
            p, number=native, dimensions=((AB, "9400"), (BC, "5000")),
            deterministic=True,
        ),
        # Raster-only: the conflicting 9700 and the control 5000 exist only as
        # pixels, together with unrelated nearby grid labels ("1", "A").
        "scan-b.pdf": lambda p: scanned_from(
            lambda q: drawing_pdf(
                q, number=raster, dimensions=((AB, "9700"), (BC, "5000")),
                deterministic=True,
            ),
            p, deterministic=True,
        ),
    }
    root = tmp_path / "model_dependent_conflict"
    root.mkdir(parents=True, exist_ok=True)
    db, cfg, run_id, mapping = run_pdf_run(
        root, pdfs, edges=(("native-a.pdf", "scan-b.pdf"),)
    )
    return CorrectiveProject(
        db=db, config=cfg, run_id=run_id, mapping=mapping,
        native_page_uid=mapping["native-a.pdf"],
        raster_page_uid=mapping["scan-b.pdf"],
        notes="native GRID A-B 9400 vs raster-only GRID A-B 9700",
    )


def native_dimensions(project: CorrectiveProject):
    """The native (PDF-text) dimensions of both sheets (what native-only sees).

    Uses the drawing set's declared default unit exactly as production does
    (:func:`detect_default_unit`), so the comparison is over comparable readings.
    """
    from bim_engine.skill_dimension import detect_default_unit

    default_unit = detect_default_unit(project.db, project.run_id)
    out = []
    for page_uid in (project.native_page_uid, project.raster_page_uid):
        out.extend(
            extract_native_dimensions(
                project.db, project.run_id, page_uid, None, default_unit=default_unit
            )
        )
    return out


def localized_dimension(
    project: CorrectiveProject,
    *,
    raw_value: str,
    element: str,
    pdf_x: float,
    pdf_y: float,
) -> DimensionObservation:
    """A validated *localized* dimension reading from the raster sheet.

    Constructed in the **shape** the model-localized dimension contract
    (``skill_dimension.validate_dimension_observations``) produces — a declared
    element (trusted only as metadata), a deterministically parsed value and a
    non-native basis — so it can never override native geometry. This helper does
    not itself call the model-dimension validator; it represents its *output*.
    """
    value = float(raw_value)
    return DimensionObservation(
        page_uid=project.raster_page_uid,
        source_identifier=project.mapping.get("scan-b.pdf"),
        raw_value=raw_value,
        value=value,
        # The drawing set's declared default unit (mm) applies, exactly as
        # ``detect_default_unit`` yields it for the native side, so the two readings
        # are genuinely comparable.
        unit="mm",
        family="length",
        direction="horizontal",
        element_identifier=element,
        property_name="span_length",
        pdf_x=pdf_x,
        pdf_y=pdf_y,
        evidence_text=f"{raw_value} printed under grid line A of span A-B",
        basis=DIM_BASIS_MODEL_LOCALIZED,
        validation_status=VALID_SHORT_LABEL_SUPPORTED,
    )


def analyze(project: CorrectiveProject, extra: list) -> object:
    """Run the deterministic comparison over native + any localized dimensions."""
    observations = native_dimensions(project) + list(extra)
    return compare_dimension_pairs(
        observations, connected_pairs=project.related_pairs
    )


def conflict_elements(analysis: object) -> set[str]:
    return {c.element_identifier for c in analysis.conflicts}


__all__ = [
    "AB",
    "BC",
    "PID",
    "PLANTED_CONFLICT",
    "CONTROL_BAND",
    "UNRELATED_NEARBY_LABELS",
    "ident",
    "CorrectiveProject",
    "project_model_dependent_conflict",
    "native_dimensions",
    "localized_dimension",
    "analyze",
    "conflict_elements",
]
