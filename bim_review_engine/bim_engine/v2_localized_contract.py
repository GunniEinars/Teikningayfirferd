"""V2 corrective action — the versioned localized-inspection response contract.

Root cause (recorded from the live Phase 9 DeepSeek V4.1 Flash qualification)
---------------------------------------------------------------------------
Thirteen genuine localized crops were dispatched; the supplied PNGs were
``121 x 121`` px (a 72 pt crop at 120 dpi). The model returned coordinates such
as ``image_x=260, image_y=560`` and ``image_x=454, image_y=416`` — far outside a
121 px image — so the shipped containment validator correctly rejected every
localized observation (``pixel (...) outside rendered image 121x121``) and no
localized evidence was ever admitted.

The failure was **not** a validator defect and **not** a render-transform defect:
the request never told the model the exact dimensions of the image, never defined
the coordinate origin/units, and described a bounded crop as "the entire page".
The model therefore answered in its own internal (image-independent) coordinate
frame. The validator refused the frame it did not ask for — the correct behaviour.

This module supplies the missing piece: a **clear, versioned response contract**
for localized inspection that

* states the exact supplied image width and height;
* defines the origin (top-left) and the units (pixels, y down);
* offers an explicit, declared **normalized** coordinate space in ``[0, 1]`` and a
  normalized bounding box, in addition to raw pixels;
* maps a declared normalized coordinate / box back to image *pixels* using the
  stated dimensions, so the **shipped (frozen) validator** does the PDF mapping
  and containment check exactly as it does for a raw pixel coordinate;
* fails closed: a declared normalized value outside ``[0, 1]`` yields no
  coordinate (the reading is rejected), and an out-of-bounds *raw pixel* value is
  NEVER reinterpreted as normalized (that would be a guessed rescale);
* additionally offers a bounded, deterministic, **single-candidate** binding used
  only when a claimed reading carries no usable coordinate at all: if the crop
  the model actually saw contains exactly one known candidate source element, the
  reading is bound to that element; if two or more candidates are present the
  binding is refused (never guessed).

Nothing here weakens containment: it converts *declared, in-range* coordinates
into the pixel frame the validator already understands, and refuses everything
else. The module is pure (no I/O, no provider) and is only reached from the
opt-in V2 paths.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .index_store import stable_hash

#: Version of the localized-inspection *response contract* (prompt + coordinate
#: mapping). Part of the provider request identity via
#: :data:`~bim_engine.v2_provider_boundary.V2_REGION_READ_PROMPT_VERSION`; bumped
#: when the contract changes materially so a result produced under an older
#: contract is never reused as current.
LOCALIZED_CONTRACT_VERSION = "1.0.0"

#: A declared normalized coordinate is accepted while inside ``[0, 1]`` expanded
#: by this tolerance (a coordinate on the exact boundary is legitimate; a value
#: 2% outside is not a different convention, it is an invalid value).
NORMALIZED_TOL = 0.02

#: The two declared coordinate spaces the contract understands.
SPACE_NORMALIZED = "normalized"
SPACE_PIXEL = "pixel"

#: Status set on an observation whose coordinates were recovered through the
#: declared normalized/box contract (a genuine, deterministic mapping — not an
#: injected success string).
VALID_LOCALIZED_NORMALIZED = "validated_localized_normalized"
#: Status set when a coordinate-less reading was bound to the single candidate
#: source element of the crop (deterministic, unambiguous binding only).
VALID_LOCALIZED_SINGLETON = "validated_localized_singleton"


def _is_localized_kind(render_kind: str | None) -> bool:
    return str(render_kind or "").lower() == "region"


@dataclass(frozen=True)
class LocalizedImageGeometry:
    """The exact image geometry the model was shown for one acquisition."""

    page_uid: str
    region_key: str
    render_kind: str
    image_width: int
    image_height: int
    image_sha256: str
    clip: tuple[float, float, float, float]

    @property
    def is_localized(self) -> bool:
        return _is_localized_kind(self.render_kind)

    @property
    def valid(self) -> bool:
        return int(self.image_width) > 0 and int(self.image_height) > 0

    def digest(self) -> str:
        return stable_hash(
            "v2-localized-geometry",
            LOCALIZED_CONTRACT_VERSION,
            self.page_uid,
            self.region_key,
            self.render_kind,
            str(int(self.image_width)),
            str(int(self.image_height)),
            self.image_sha256,
            *(round(float(v), 2) for v in self.clip),
        )

    def to_dict(self) -> dict:
        return {
            "contract_version": LOCALIZED_CONTRACT_VERSION,
            "page_uid": self.page_uid,
            "region_key": self.region_key,
            "render_kind": self.render_kind,
            "image_width": int(self.image_width),
            "image_height": int(self.image_height),
            "image_sha256": self.image_sha256,
            "clip": [round(float(v), 2) for v in self.clip],
        }


def geometry_from_render(render: Any, *, page_uid: str, region_key: str = "") -> LocalizedImageGeometry | None:
    """Build the geometry from a shipped :class:`RenderedImage` (or render double).

    The dimensions recorded are the **provider-delivered** image dimensions
    (``provider_img_width``/``provider_img_height``), because that is the image the
    model actually receives after any transport downscale. The shipped validator
    interprets a raw ``image_x/image_y`` in exactly that provider-normalized frame,
    so a normalized coordinate must be mapped with the same dimensions — otherwise
    a provider-downscaled render (any page over the provider pixel budget) would be
    mapped twice and yield a wrong PDF coordinate.
    """
    if render is None:
        return None
    width = int(getattr(render, "provider_img_width", 0) or 0)
    height = int(getattr(render, "provider_img_height", 0) or 0)
    if width <= 0 or height <= 0:
        try:
            width = int(getattr(render, "img_width"))
            height = int(getattr(render, "img_height"))
        except (TypeError, ValueError):
            return None
    if width <= 0 or height <= 0:
        return None
    clip = tuple(float(v) for v in (getattr(render, "clip", (0.0, 0.0, 0.0, 0.0)) or (0.0, 0.0, 0.0, 0.0)))
    return LocalizedImageGeometry(
        page_uid=str(page_uid or ""),
        region_key=str(region_key or ""),
        render_kind=str(getattr(render, "render_kind", "") or ""),
        image_width=width,
        image_height=height,
        image_sha256=str(getattr(render, "image_sha256", "") or ""),
        clip=(clip + (0.0, 0.0, 0.0, 0.0))[:4],
    )


def contract_prompt_lines(geometry: LocalizedImageGeometry | None) -> str:
    """The coordinate-contract section appended to the region-read prompt.

    Absent geometry (a legacy caller) adds nothing: the historical prompt is
    unchanged, so no existing behaviour is silently altered.
    """
    if geometry is None or not geometry.valid:
        return ""
    if geometry.is_localized:
        subject = (
            f"The supplied image is a LOCALIZED CROP of the source page, "
            f"{geometry.image_width} x {geometry.image_height} pixels, NOT the whole "
            "page. Read only what is visible inside this crop."
        )
    else:
        subject = (
            f"The supplied image is the whole page rendered at "
            f"{geometry.image_width} x {geometry.image_height} pixels."
        )
    return (
        "COORDINATE CONTRACT (version "
        f"{LOCALIZED_CONTRACT_VERSION}):\n"
        f"- {subject}\n"
        f"- The image is exactly {geometry.image_width} pixels wide and "
        f"{geometry.image_height} pixels high.\n"
        "- The origin (0,0) is the TOP-LEFT corner; x increases to the right and y "
        "increases downward.\n"
        "- Report each reading's location using NORMALIZED coordinates relative to "
        "THIS image, in the range 0.0 to 1.0:\n"
        '    "coordinate_space": "normalized",\n'
        '    "x_norm": <0.0-1.0>, "y_norm": <0.0-1.0>,\n'
        '    "box_norm": [x0, y0, x1, y1]   // the bounding box of the text you read\n'
        "- x_norm/y_norm are fractions of THIS image's width/height measured from "
        "its top-left corner. Do NOT use page coordinates, millimetres or any other "
        "frame. 0.5,0.5 is the exact centre of this image.\n"
        "- A value outside 0.0-1.0 is invalid; the reading will be discarded rather "
        "than guessed.\n"
        "- If you prefer raw pixels, report them in `image_x`/`image_y` and set "
        '"coordinate_space": "pixel"; they must fall within '
        f"0-{geometry.image_width} and 0-{geometry.image_height}.\n"
    )


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def _normalized_value(value: Any) -> float | None:
    f = _as_float(value)
    if f is None:
        return None
    if f < -NORMALIZED_TOL or f > 1.0 + NORMALIZED_TOL:
        return None
    return min(1.0, max(0.0, f))


def normalized_to_pixel(
    x_norm: Any, y_norm: Any, geometry: LocalizedImageGeometry
) -> tuple[float, float] | None:
    """Map a declared normalized point to an in-bounds image pixel (or ``None``)."""
    if not geometry.valid:
        return None
    xn = _normalized_value(x_norm)
    yn = _normalized_value(y_norm)
    if xn is None or yn is None:
        return None
    px = xn * float(geometry.image_width)
    py = yn * float(geometry.image_height)
    return (round(px, 4), round(py, 4))


def box_to_pixel(
    box: Sequence[Any], geometry: LocalizedImageGeometry
) -> tuple[float, float] | None:
    """Map a declared normalized bbox to the centre pixel of the box (or ``None``)."""
    if not geometry.valid:
        return None
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return None
    vals = [_normalized_value(v) for v in box]
    if any(v is None for v in vals):
        return None
    x0, y0, x1, y1 = (float(v) for v in vals)  # type: ignore[arg-type]
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    cx = ((x0 + x1) / 2.0) * float(geometry.image_width)
    cy = ((y0 + y1) / 2.0) * float(geometry.image_height)
    return (round(cx, 4), round(cy, 4))


def pixel_in_bounds(x: Any, y: Any, geometry: LocalizedImageGeometry) -> bool:
    fx = _as_float(x)
    fy = _as_float(y)
    if fx is None or fy is None:
        return False
    return (
        -1.0 <= fx <= float(geometry.image_width) + 1.0
        and -1.0 <= fy <= float(geometry.image_height) + 1.0
    )


def _declared_space(item: Mapping[str, Any]) -> str | None:
    raw = item.get("coordinate_space")
    if raw is None:
        return None
    return str(raw).strip().lower() or None


def _coerce_entry(
    item: Mapping[str, Any], geometry: LocalizedImageGeometry
) -> tuple[dict | None, str | None]:
    """Return ``(item_or_None, note)`` with declared coordinates rewritten to pixels.

    Deterministic and fail-closed:

    * an explicit ``coordinate_space == "pixel"`` is honoured verbatim — a raw
      pixel coordinate is left untouched and the shipped validator decides whether
      it is inside the image (an out-of-bounds raw pixel is never reinterpreted as
      normalized);
    * a declared normalized space (``coordinate_space == "normalized"``, or, when
      no space is declared, an ``x_norm``/``y_norm``/``box_norm`` present) is mapped
      through the stated (provider-delivered) dimensions;
    * a declared normalized value outside ``[0, 1]``, or a malformed box, makes the
      whole reading **discarded** (``None``): it is never admitted coordinate-less
      and never rescaled.
    """
    if not geometry.valid:
        return dict(item), None
    space = _declared_space(item)
    out = dict(item)
    if space == SPACE_PIXEL:
        return out, None
    has_norm = item.get("x_norm") is not None or item.get("y_norm") is not None
    box = item.get("box_norm")
    wants_normalized = space == SPACE_NORMALIZED or (space is None and (has_norm or box is not None))
    if not wants_normalized:
        return out, None

    mapped: tuple[float, float] | None = None
    if has_norm:
        mapped = normalized_to_pixel(item.get("x_norm"), item.get("y_norm"), geometry)
    if mapped is None and box is not None:
        mapped = box_to_pixel(box, geometry)  # type: ignore[arg-type]
    if mapped is None:
        # Declared normalized but unusable: discard the reading. It is NOT admitted
        # coordinate-less (which the shipped validator would otherwise treat as a
        # valid, location-free reading) and NOT rescaled.
        return None, (
            "declared normalized coordinate/box is missing, malformed or outside "
            "0.0-1.0; the reading is discarded rather than guessed"
        )
    out["image_x"], out["image_y"] = mapped
    # The declared normalized coordinate has been converted to the (provider)
    # pixel frame the shipped validator understands; record provenance.
    out["_localized_coordinate_space"] = SPACE_NORMALIZED
    return out, (
        "coordinate recovered from the declared normalized contract "
        f"({geometry.image_width}x{geometry.image_height} px delivered image)"
    )


def apply_coordinate_contract(
    obj: Any, geometry: LocalizedImageGeometry | None
) -> tuple[Any, tuple[str, ...]]:
    """Return ``(obj', notes)`` with declared coordinates mapped to image pixels.

    ``obj`` is the parsed provider response (a mapping). Only the coordinate
    fields of observation-like objects are rewritten; every other field is
    preserved verbatim so the shipped validator still performs all semantic
    checks. A non-mapping ``obj`` is returned unchanged.
    """
    if geometry is None or not isinstance(obj, dict):
        return obj, ()
    notes: list[str] = []
    out = dict(obj)
    for key in ("observations", "markers", "potential_inconsistencies"):
        entries = obj.get(key)
        if not isinstance(entries, list):
            continue
        new_entries: list[Any] = []
        for entry in entries:
            if not isinstance(entry, dict):
                new_entries.append(entry)
                continue
            rewritten, note = _coerce_entry(entry, geometry)
            if note:
                notes.append(f"{key}: {note}")
            if rewritten is None:
                # A declared-but-unusable normalized reading is discarded, not
                # admitted coordinate-less (fail closed).
                continue
            new_entries.append(rewritten)
        out[key] = new_entries
    return out, tuple(notes)


# ---------------------------------------------------------------------------
# Deterministic single-candidate binding (bounded evidence-preserving fallback)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CandidateElement:
    """A known source element that could be the subject of a localized reading."""

    identity_key: str
    pdf_x: float | None
    pdf_y: float | None
    label: str = ""


@dataclass(frozen=True)
class SingletonBinding:
    """The result of the single-candidate binding check for one crop."""

    bound: bool
    identity_key: str | None
    pdf_x: float | None
    pdf_y: float | None
    candidate_count: int
    reason: str

    def to_dict(self) -> dict:
        return {
            "bound": self.bound,
            "identity_key": self.identity_key,
            "pdf_x": self.pdf_x,
            "pdf_y": self.pdf_y,
            "candidate_count": self.candidate_count,
            "reason": self.reason,
            "contract_version": LOCALIZED_CONTRACT_VERSION,
        }


def candidates_within(
    clip: Sequence[float] | None, candidates: Sequence[CandidateElement]
) -> tuple[CandidateElement, ...]:
    """The candidate elements whose source coordinate lies inside ``clip``."""
    if clip is None or len(clip) != 4:
        return ()
    x0, y0, x1, y1 = (float(v) for v in clip)
    inside: list[CandidateElement] = []
    for c in candidates:
        if c.pdf_x is None or c.pdf_y is None:
            continue
        if x0 - 0.5 <= float(c.pdf_x) <= x1 + 0.5 and y0 - 0.5 <= float(c.pdf_y) <= y1 + 0.5:
            inside.append(c)
    return tuple(inside)


def singleton_binding(
    clip: Sequence[float] | None, candidates: Sequence[CandidateElement]
) -> SingletonBinding:
    """Bind a coordinate-less reading to the crop's single candidate, or refuse.

    Bound only when exactly ONE known candidate source element lies inside the
    crop the model actually saw; with zero or two-or-more candidates the binding
    is refused (a reading is never upgraded while plausible source elements remain
    indistinguishable).
    """
    inside = candidates_within(clip, candidates)
    if len(inside) == 1:
        c = inside[0]
        return SingletonBinding(
            bound=True,
            identity_key=c.identity_key,
            pdf_x=float(c.pdf_x) if c.pdf_x is not None else None,
            pdf_y=float(c.pdf_y) if c.pdf_y is not None else None,
            candidate_count=1,
            reason=(
                "the localized crop contains exactly one candidate source element; "
                "the reading is bound to that element deterministically"
            ),
        )
    return SingletonBinding(
        bound=False,
        identity_key=None,
        pdf_x=None,
        pdf_y=None,
        candidate_count=len(inside),
        reason=(
            "no candidate source element lies inside the crop"
            if not inside
            else f"{len(inside)} candidate source elements remain distinguishable "
            "inside the crop; not upgraded"
        ),
    )


__all__ = [
    "LOCALIZED_CONTRACT_VERSION",
    "NORMALIZED_TOL",
    "SPACE_NORMALIZED",
    "SPACE_PIXEL",
    "VALID_LOCALIZED_NORMALIZED",
    "VALID_LOCALIZED_SINGLETON",
    "LocalizedImageGeometry",
    "geometry_from_render",
    "contract_prompt_lines",
    "normalized_to_pixel",
    "box_to_pixel",
    "pixel_in_bounds",
    "apply_coordinate_contract",
    "CandidateElement",
    "SingletonBinding",
    "candidates_within",
    "singleton_binding",
]
