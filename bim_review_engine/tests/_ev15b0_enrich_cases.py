"""Deterministic inputs for the Icelandic parity test of ``_enrich_candidate`` (EV-15B-0)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Cand:
    title_is: str = "Grunntitill"
    summary_is: str = "Grunnsamantekt."
    detail_is: str = "Grunnupplýsingar."
    reviewer_action_is: str = "Grunnaðgerð."
    uncertainty_is: str = "Grunnóvissa."
    comparison: dict = field(default_factory=dict)
    category: str = "dimension"
    canonical_category: str = "dimension"
    severity: str = "inquiry"
    confidence: str = "medium"
    fingerprint: str = "fp"
    duplicate_group_key: str = "dg"


def _side(rev, x, y, chain, page):
    return {"revision": rev, "pdf_x": x, "pdf_y": y, "chain_key": chain,
            "page_index": page, "unit": "mm", "source_identifier": f"S-{rev}",
            "scale": "1:50", "value": 300.0}


def cases():
    base_record = {
        "element_identifier": "S2", "property_name": "cross_section_width",
        "source": {"value": 300.0, "unit": "mm", "raw_value": "300"},
        "target": {"value": 350.0, "unit": "mm", "raw_value": "350"},
        "outcome": "different", "direction": "x",
    }
    out = {}
    out["default"] = dict(base_record)
    out["default_noprop"] = {**base_record, "property_name": "other"}
    out["ocr"] = {**base_record, "ocr_assisted": True}
    out["annotation"] = {**base_record, "pipeline": "v1_general_annotation"}
    out["annotation_ocr"] = {**base_record, "pipeline": "v1_general_annotation", "ocr_assisted": True}
    cv = {"source_view": {"view_heading": "Snið A-A", "view_key": "v1"},
          "target_view": {"view_heading": "Snið B-B", "view_key": "v2"}}
    out["cross_view"] = {**base_record, "cross_view": cv}
    out["cross_view_ocr"] = {**base_record, "cross_view": cv, "ocr_assisted": True}
    out["cross_view_noheading"] = {**base_record, "cross_view": {"source_view": {"view_key": "k1"}, "target_view": {}}}
    rp = {"source": _side("A", 12.34, 56.78, "abcdefghijklmnop", 3),
          "target": _side("B", None, None, "", 4),
          "base_identifier": "S-101", "delta": 50.0}
    out["revision"] = {**base_record, "revision_pair": rp}
    out["revision_nodelta"] = {**base_record, "revision_pair": {**rp, "delta": None}}
    out["revision_noprop"] = {**base_record, "property_name": "x", "revision_pair": rp}
    ds = {"source": {"label": "L1"}, "target": {"label": "L2"},
          "element_identifier": "E7", "delta": 25.0,
          "identity": {"page_structure_jaccard": 0.912345, "structural_floor": 0.85,
                       "project_identity_sha256": "p", "drawing_title_sha256": "t"}}
    out["duplicate"] = {**base_record, "duplicate_submission": ds}
    out["duplicate_nojaccard"] = {**base_record, "duplicate_submission": {**ds, "delta": None, "identity": {}}}
    return out
