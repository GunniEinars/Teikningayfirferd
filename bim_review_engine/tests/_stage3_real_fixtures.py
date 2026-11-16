"""High-resolution synthetic raster fixtures for real Stage 3 OCR acceptance."""

from __future__ import annotations

from pathlib import Path

import fitz
from PIL import Image, ImageDraw, ImageFont

from tests._pdf_save import save_deterministic

ARIAL = Path(r"C:\Windows\Fonts\arial.ttf")
DPI = 200


def _font(size_pt: float, dpi: int) -> ImageFont.FreeTypeFont:
    if not ARIAL.is_file():
        raise RuntimeError("Real OCR fixtures require Arial on Windows")
    return ImageFont.truetype(str(ARIAL), max(10, int(round(size_pt * dpi / 72.0))))


def _draw_border(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    draw.rectangle([20, 20, width - 20, height - 20], outline="black", width=4)
    for index in range(12):
        y = 70 + index * 90
        draw.line([50, y, width - 50, y], fill="black", width=2)


def _draw_titleblock(
    draw: ImageDraw.ImageDraw,
    *,
    x: int,
    y: int,
    number: str,
    revision: str = "C",
    scale: str = "1:50",
    label_pt: float = 12.0,
    value_pt: float = 20.0,
    dpi: int = DPI,
    label_number: str = "DRAWING NO.",
    label_revision: str = "REVISION",
    label_scale: str = "SCALE",
) -> None:
    label = _font(label_pt, dpi)
    value = _font(value_pt, dpi)
    rows = (
        (label_number, number, label, value, 0),
        (label_revision, revision, label, value, 110),
        (label_scale, scale, label, value, 220),
        # EV-15B-8F: a sheet identity needs three distinct non-revision field labels near the
        # drawing-number label; a real title block carries more than the minimal three.
        ("DATE", "16.03.2024", label, value, 330),
    )
    for text, val, label_font, value_font, offset in rows:
        draw.text((x, y + offset), text, fill="black", font=label_font)
        draw.text((x, y + offset + 45), val, fill="black", font=value_font)


def build_raster_text_pdf(
    path: Path,
    *,
    page_w_pt: float = 842.0,
    page_h_pt: float = 1191.0,
    number: str = "A-101",
    revision: str = "C",
    scale: str = "1:50",
    ambiguous: bool = False,
    dpi: int = DPI,
    label_number: str = "DRAWING NO.",
    label_revision: str = "REVISION",
    label_scale: str = "SCALE",
) -> tuple[Path, dict]:
    width = int(round(page_w_pt / 72.0 * dpi))
    height = int(round(page_h_pt / 72.0 * dpi))
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    _draw_border(draw, width, height)
    x = int(width * 0.62)
    y = int(height * 0.70)
    _draw_titleblock(
        draw,
        x=x,
        y=y,
        number="A-1O1" if ambiguous else number,
        revision=revision,
        scale=scale,
        label_pt=14.0,
        value_pt=22.0,
        dpi=dpi,
        label_number=label_number,
        label_revision=label_revision,
        label_scale=label_scale,
    )
    png = path.with_suffix(".png")
    image.save(png, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=page_w_pt, height=page_h_pt)
    page.insert_image(fitz.Rect(0, 0, page_w_pt, page_h_pt), filename=str(png))
    save_deterministic(doc, path)
    doc.close()
    return path, {
        "layout": "raster_only",
        "page_size": "A3" if page_w_pt < 900 else "large",
        "number": "A-1O1" if ambiguous else number,
        "revision": revision,
        "scale": scale,
        "dpi": dpi,
        "pixels": (width, height),
    }


def _titleblock_image(
    path: Path,
    *,
    width_pt: float,
    height_pt: float,
    number: str,
    revision: str = "C",
    scale: str = "1:50",
    dpi: int = DPI,
) -> Path:
    width = int(round(width_pt / 72.0 * dpi))
    height = int(round(height_pt / 72.0 * dpi))
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    _draw_border(draw, width, height)
    _draw_titleblock(
        draw,
        x=int(width * 0.08),
        y=int(height * 0.10),
        number=number,
        revision=revision,
        scale=scale,
        label_pt=14.0,
        value_pt=22.0,
        dpi=dpi,
    )
    image.save(path, format="PNG")
    return path


def build_mixed_scanned_titleblock_pdf(
    path: Path,
    *,
    page_w_pt: float = 842.0,
    page_h_pt: float = 1191.0,
    number: str = "A-101",
) -> tuple[Path, dict]:
    rect = (page_w_pt * 0.56, page_h_pt * 0.56, page_w_pt, page_h_pt)
    png = _titleblock_image(
        path.with_suffix(".png"),
        width_pt=rect[2] - rect[0],
        height_pt=rect[3] - rect[1],
        number=number,
    )
    doc = fitz.open()
    page = doc.new_page(width=page_w_pt, height=page_h_pt)
    page.insert_text((60, 100), "GENERAL NOTES", fontsize=18, fontname="helv")
    page.insert_text(
        (60, 140), "ALL DIMENSIONS IN MILLIMETRES", fontsize=12, fontname="helv"
    )
    page.insert_image(fitz.Rect(*rect), filename=str(png))
    save_deterministic(doc, path)
    doc.close()
    return path, {"layout": "mixed_scanned_titleblock", "number": number}


def build_native_ocr_conflicting_titleblock_pdf(
    path: Path,
    *,
    page_w_pt: float = 842.0,
    page_h_pt: float = 1191.0,
    native_number: str = "A-101",
    ocr_number: str = "A-201",
) -> tuple[Path, dict]:
    """Native title block A-101 and a scanned competing value A-201.

    The native label/value live in an invisible text layer (the authoritative
    label slot). The scanned strip covers the same title-block region and
    contains only the competing value, so real OCR produces a spatial candidate
    without a second label slot. The existing identity parser therefore keeps
    native A-101 as the selected identifier while the coverage projection can
    expose the competing A-201 observation.
    """

    x = page_w_pt * 0.62
    y = page_h_pt * 0.64
    rect = (x - 20.0, y - 10.0, x + 250.0, y + 100.0)
    width = int(round((rect[2] - rect[0]) / 72.0 * DPI))
    height = int(round((rect[3] - rect[1]) / 72.0 * DPI))
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle([8, 8, width - 8, height - 8], outline="black", width=3)
    draw.text(
        (int(width * 0.23), int(height * 0.10)),
        ocr_number,
        fill="black",
        font=_font(22.0, DPI),
    )
    png = path.with_suffix(".png")
    image.save(png, format="PNG")

    doc = fitz.open()
    page = doc.new_page(width=page_w_pt, height=page_h_pt)
    for text, dy, size in (
        ("DRAWING NO.", 0, 14),
        (native_number, 14, 22),
        ("REVISION", 34, 14),
        ("C", 48, 22),
        ("SCALE", 68, 14),
        ("1:50", 82, 22),
    ):
        page.insert_text(
            (x, y + dy + 10), text, fontsize=size, fontname="helv", render_mode=3
        )
    page.insert_image(fitz.Rect(*rect), filename=str(png))
    save_deterministic(doc, path)
    doc.close()
    return path, {
        "layout": "native_ocr_conflicting_titleblock",
        "native_number": native_number,
        "ocr_number": ocr_number,
    }


def build_native_titleblock_scanned_reference_pdf(
    path: Path,
    *,
    page_w_pt: float = 842.0,
    page_h_pt: float = 1191.0,
    number: str = "A-101",
    target: str = "S-202",
) -> tuple[Path, dict]:
    rect = (40.0, 40.0, page_w_pt * 0.42, page_h_pt * 0.30)
    width = int(round((rect[2] - rect[0]) / 72.0 * DPI))
    height = int(round((rect[3] - rect[1]) / 72.0 * DPI))
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle([10, 10, width - 10, height - 10], outline="black", width=3)
    draw.text(
        (30, int(height * 0.35)),
        f"SJÁ {target}",
        fill="black",
        font=_font(24.0, DPI),
    )
    png = path.with_suffix(".png")
    image.save(png, format="PNG")

    x = page_w_pt * 0.62
    y = page_h_pt * 0.64
    doc = fitz.open()
    page = doc.new_page(width=page_w_pt, height=page_h_pt)
    for text, dy, size in (
        ("DRAWING NO.", 0, 8),
        (number, 14, 12),
        ("REVISION", 34, 8),
        ("C", 48, 12),
        ("SCALE", 68, 8),
        ("1:50", 82, 12),
    ):
        page.insert_text((x, y + dy), text, fontsize=size, fontname="helv")
    page.insert_image(fitz.Rect(*rect), filename=str(png))
    save_deterministic(doc, path)
    doc.close()
    return path, {
        "layout": "native_titleblock_scanned_reference",
        "number": number,
        "target": target,
    }


def build_blank_raster_pdf(
    path: Path,
    *,
    page_w_pt: float = 842.0,
    page_h_pt: float = 1191.0,
) -> tuple[Path, dict]:
    width = int(round(page_w_pt / 72.0 * DPI))
    height = int(round(page_h_pt / 72.0 * DPI))
    image = Image.new("RGB", (width, height), "white")
    png = path.with_suffix(".png")
    image.save(png, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=page_w_pt, height=page_h_pt)
    page.insert_image(fitz.Rect(0, 0, page_w_pt, page_h_pt), filename=str(png))
    save_deterministic(doc, path)
    doc.close()
    return path, {"layout": "blank_raster", "number": None}


def build_native_dense_pdf(
    path: Path,
    *,
    page_w_pt: float = 842.0,
    page_h_pt: float = 1191.0,
    number: str = "A-101",
) -> tuple[Path, dict]:
    doc = fitz.open()
    page = doc.new_page(width=page_w_pt, height=page_h_pt)
    for index in range(24):
        page.insert_text(
            (60, 90 + index * 28),
            f"NOTE {index + 1}: COORDINATE WITH ARCHITECT AND STRUCTURE",
            fontsize=10,
            fontname="helv",
        )
    x = page_w_pt * 0.62
    y = page_h_pt * 0.64
    for text, dy, size in (
        ("DRAWING NO.", 0, 8),
        (number, 14, 12),
        ("REVISION", 34, 8),
        ("C", 48, 12),
        ("SCALE", 68, 8),
        ("1:50", 82, 12),
    ):
        page.insert_text((x, y + dy), text, fontsize=size, fontname="helv")
    save_deterministic(doc, path)
    doc.close()
    return path, {"layout": "native_dense", "number": number}

# ---------------------------------------------------------------------------
# Rotation / skew fixtures with independent coordinate ground truth
# ---------------------------------------------------------------------------

import math

from PIL import ImageFont


def _rotation_font(size: int):
    for name in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _rotated_size(width: int, height: int, degrees: float) -> tuple[int, int]:
    theta = math.radians(degrees)
    return (
        int(math.ceil(abs(width * math.cos(theta)) + abs(height * math.sin(theta)))),
        int(math.ceil(abs(width * math.sin(theta)) + abs(height * math.cos(theta)))),
    )


def _forward_rotate_point(
    x: float, y: float, degrees: float, width: int, height: int
) -> tuple[float, float]:
    """PIL-compatible forward transform in top-left image coordinates."""

    theta = math.radians(degrees)
    out_w, out_h = _rotated_size(width, height, degrees)
    cx, cy = width / 2.0, height / 2.0
    cx2, cy2 = out_w / 2.0, out_h / 2.0
    dx, dy = x - cx, y - cy
    return (
        math.cos(theta) * dx + math.sin(theta) * dy + cx2,
        -math.sin(theta) * dx + math.cos(theta) * dy + cy2,
    )


def _draw_rotation_titleblock(
    image: Image.Image,
    *,
    number: str = "A-101",
    origin: tuple[int, int] | None = None,
) -> dict[str, tuple[float, float]]:
    """Draw a readable title block and return each text's source-pixel centre."""

    draw = ImageDraw.Draw(image)
    font_small = _rotation_font(26)
    font_large = _rotation_font(42)
    width, height = image.size
    ox, oy = origin or (int(width * 0.08), int(height * 0.50))
    rows = (
        ("DRAWING NO.", font_small, 0),
        (number, font_large, 44),
        ("REVISION", font_small, 110),
        ("C", font_large, 150),
        ("SCALE", font_small, 216),
        ("1:50", font_large, 256),
        ("DATE", font_small, 322),
        ("16.03.2024", font_large, 362),
    )
    boxes: dict[str, tuple[float, float]] = {}
    for text, font, offset in rows:
        draw.text((ox, oy + offset), text, fill="black", font=font)
        bbox = draw.textbbox((ox, oy + offset), text, font=font)
        boxes[text] = ((bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0)
    return boxes


def _rotate_on_canvas(
    image: Image.Image, degrees: float
) -> tuple[Image.Image, int, int]:
    """Rotate the image (expanded) and paste it on a white canvas of the same aspect."""

    rotated = image.rotate(degrees, resample=Image.BICUBIC, expand=True, fillcolor="white")
    return rotated, rotated.width, rotated.height


def build_rotated_raster_titleblock(
    path: Path,
    *,
    rotation: int,
    number: str = "A-101",
    size: tuple[int, int] = (1200, 1600),
) -> dict[str, object]:
    """A scanned-like page whose title block is rotated by 0/90/180/270 degrees."""

    source = Image.new("RGB", size, "white")
    centers = _draw_rotation_titleblock(source, number=number)
    rotated, out_w, out_h = _rotate_on_canvas(source, float(rotation))
    rotated.save(path)
    return {
        "image_path": path,
        "rotation": rotation,
        "image_size": (out_w, out_h),
        "source_size": size,
        "centers": centers,
    }


def build_skewed_raster_titleblock(
    path: Path,
    *,
    degrees: float = 5.0,
    number: str = "A-101",
    size: tuple[int, int] = (1200, 1600),
) -> dict[str, object]:
    source = Image.new("RGB", size, "white")
    centers = _draw_rotation_titleblock(source, number=number)
    rotated, out_w, out_h = _rotate_on_canvas(source, degrees)
    rotated.save(path)
    return {
        "image_path": path,
        "skew_degrees": degrees,
        "image_size": (out_w, out_h),
        "source_size": size,
        "centers": centers,
    }


def _pdf_with_image(
    path: Path,
    image_path: Path,
    *,
    rect: tuple[float, float, float, float],
    width: float = 842.0,
    height: float = 1191.0,
    native_lines: tuple[tuple[str, float, float, float], ...] = (),
) -> tuple[float, float, float, float]:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=width, height=height)
    for text, x, y, fontsize in native_lines:
        page.insert_text((x, y), text, fontsize=fontsize, fontname="helv")
    page.insert_image(fitz.Rect(rect), filename=str(image_path))
    info = page.get_image_info()
    bbox = tuple(float(v) for v in info[0]["bbox"]) if info else tuple(rect)
    save_deterministic(doc, path)
    doc.close()
    return bbox


def build_rotated_titleblock_pdf(
    path: Path,
    *,
    rotation: int,
    number: str = "A-101",
    width: float = 842.0,
    height: float = 1191.0,
) -> dict[str, object]:
    """Full-page rotated raster title block with expected PDF text centres."""

    image_path = path.with_suffix(f".rot{rotation}.png")
    meta = build_rotated_raster_titleblock(
        image_path, rotation=rotation, number=number
    )
    image_bbox = _pdf_with_image(
        path, image_path, rect=(0.0, 0.0, width, height)
    )
    out_w, out_h = meta["image_size"]
    src_w, src_h = meta["source_size"]
    expected: dict[str, tuple[float, float]] = {}
    for text, (cx, cy) in meta["centers"].items():
        rx, ry = _forward_rotate_point(cx, cy, float(rotation), src_w, src_h)
        expected[text] = (
            image_bbox[0] + rx / out_w * (image_bbox[2] - image_bbox[0]),
            image_bbox[1] + ry / out_h * (image_bbox[3] - image_bbox[1]),
        )
    return {"path": path, "expected": expected, "rotation": rotation, "image_bbox": image_bbox}


def build_skewed_titleblock_pdf(
    path: Path,
    *,
    degrees: float = 5.0,
    number: str = "A-101",
    width: float = 842.0,
    height: float = 1191.0,
) -> dict[str, object]:
    image_path = path.with_suffix(".skew.png")
    meta = build_skewed_raster_titleblock(
        image_path, degrees=degrees, number=number
    )
    image_bbox = _pdf_with_image(
        path, image_path, rect=(0.0, 0.0, width, height)
    )
    out_w, out_h = meta["image_size"]
    src_w, src_h = meta["source_size"]
    expected: dict[str, tuple[float, float]] = {}
    for text, (cx, cy) in meta["centers"].items():
        rx, ry = _forward_rotate_point(cx, cy, float(degrees), src_w, src_h)
        expected[text] = (
            image_bbox[0] + rx / out_w * (image_bbox[2] - image_bbox[0]),
            image_bbox[1] + ry / out_h * (image_bbox[3] - image_bbox[1]),
        )
    return {"path": path, "expected": expected, "skew_degrees": degrees, "image_bbox": image_bbox}


def build_mixed_rotated_titleblock_pdf(
    path: Path,
    *,
    rotation: int = 90,
    number: str = "A-101",
    width: float = 842.0,
    height: float = 1191.0,
) -> dict[str, object]:
    """Native body text plus a rotated scanned title block in the lower right."""

    source = Image.new("RGB", (700, 500), "white")
    centers = _draw_rotation_titleblock(
        source, number=number, origin=(40, 60)
    )
    rotated, out_w, out_h = _rotate_on_canvas(source, float(rotation))
    image_path = path.with_suffix(f".mixed{rotation}.png")
    rotated.save(image_path)
    rect = (width * 0.48, height * 0.62, width * 0.98, height * 0.98)
    native = (
        ("GENERAL NOTES", 50.0, 70.0, 14.0),
        ("1. ALL DIMENSIONS IN MILLIMETRES", 50.0, 96.0, 9.0),
        ("2. DO NOT SCALE DRAWING", 50.0, 114.0, 9.0),
        ("3. VERIFY ON SITE", 50.0, 132.0, 9.0),
    )
    image_bbox = _pdf_with_image(
        path, image_path, rect=rect, width=width, height=height, native_lines=native
    )
    expected: dict[str, tuple[float, float]] = {}
    for text, (cx, cy) in centers.items():
        rx, ry = _forward_rotate_point(cx, cy, float(rotation), 700, 500)
        expected[text] = (
            image_bbox[0] + rx / out_w * (image_bbox[2] - image_bbox[0]),
            image_bbox[1] + ry / out_h * (image_bbox[3] - image_bbox[1]),
        )
    return {
        "path": path,
        "expected": expected,
        "rotation": rotation,
        "rect": rect,
        "image_bbox": image_bbox,
    }


def build_rotated_reference_raster(
    path: Path,
    *,
    rotation: int = 90,
    width: float = 842.0,
    height: float = 1191.0,
) -> dict[str, object]:
    """A scanned page with a rotated detail reference and no title block."""

    source = Image.new("RGB", (1200, 1600), "white")
    draw = ImageDraw.Draw(source)
    font = _rotation_font(40)
    draw.text((90, 700), "SEE S-202", fill="black", font=font)
    rotated, out_w, out_h = _rotate_on_canvas(source, float(rotation))
    image_path = path.with_suffix(".ref.png")
    rotated.save(image_path)
    _pdf_with_image(path, image_path, rect=(0.0, 0.0, width, height))
    return {"path": path, "rotation": rotation, "image_size": (out_w, out_h)}


def build_deskew_activation_titleblock_pdf(
    path: Path,
    *,
    degrees: float = 5.0,
    number: str = "A-101",
    width: float = 842.0,
    height: float = 1191.0,
) -> dict[str, object]:
    """Small, low-contrast, noisy title block that activates real deskew.

    The independent ground truth is the unrotated text layout; the PDF is a
    raster image rotated by ``degrees``. This fixture intentionally uses a
    degraded scan so the real RapidOCR deskew fallback is exercised rather than
    silently skipped as a strong upright read.
    """

    import numpy as np

    image = Image.new("RGB", (1200, 900), "white")
    draw = ImageDraw.Draw(image)
    small = ImageFont.truetype(str(ARIAL), 12)
    big = ImageFont.truetype(str(ARIAL), 44)
    x, y = 100, 400
    draw.text((x, y), "DRAWING NO.", fill=(120, 120, 120), font=small)
    draw.text((x, y + 30), number, fill=(40, 40, 40), font=big)
    draw.text((x, y + 110), "REVISION", fill=(130, 130, 130), font=small)
    draw.text((x, y + 140), "C", fill=(130, 130, 130), font=small)
    draw.text((x, y + 200), "SCALE", fill=(130, 130, 130), font=small)
    draw.text((x, y + 230), "1:50", fill=(130, 130, 130), font=small)
    array = np.asarray(image).astype(np.int16)
    rng = np.random.default_rng(11)
    array = np.clip(array + rng.normal(0, 4, array.shape), 0, 255).astype(np.uint8)
    image = Image.fromarray(array).rotate(
        float(degrees), resample=Image.BICUBIC, expand=True, fillcolor="white"
    )
    image_path = path.with_suffix(".deskew.png")
    image.save(image_path)
    image_bbox = _pdf_with_image(
        path, image_path, rect=(0.0, 0.0, width, height)
    )
    return {
        "path": path,
        "skew_degrees": degrees,
        "image_bbox": image_bbox,
        "number": number,
        "source_size": (1400, 1000),
    }
