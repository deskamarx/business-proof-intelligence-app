"""Image loading, orientation correction and OCR-oriented normalisation.

Original files are never modified.  Everything here operates on in-memory
copies or files under ``storage/derivatives``.  Only Pillow is required so the
same code runs on desktop, cloud and Android (Chaquopy) without OpenCV/NumPy.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import ExifTags, Image, ImageEnhance, ImageOps, ImageStat

try:  # HEIC support is optional depending on the platform wheel.
    import pillow_heif

    pillow_heif.register_heif_opener()
    HEIF_AVAILABLE = True
except Exception:  # pragma: no cover - optional dependency
    HEIF_AVAILABLE = False


@dataclass
class LoadedImage:
    image: Image.Image
    width: int
    height: int
    mode: str
    exif: dict[str, Any] = field(default_factory=dict)
    orientation_applied: bool = False


class ImageLoadError(RuntimeError):
    pass


def load_image(path: str | Path) -> LoadedImage:
    path = Path(path)
    if not path.exists():
        raise ImageLoadError(f"file not found: {path}")
    try:
        with Image.open(path) as opened:
            opened.load()
            exif_raw = opened.getexif()
            exif = {}
            if exif_raw:
                for tag_id, value in exif_raw.items():
                    tag = ExifTags.TAGS.get(tag_id, str(tag_id))
                    if isinstance(value, bytes):
                        try:
                            value = value.decode("utf-8", errors="replace")[:500]
                        except Exception:
                            value = "<binary>"
                    exif[str(tag)] = value if isinstance(value, (str, int, float)) else str(value)
            orientation = int(exif_raw.get(274, 1)) if exif_raw else 1
            image = ImageOps.exif_transpose(opened)
            image = image.convert("RGB")
            return LoadedImage(
                image=image,
                width=image.width,
                height=image.height,
                mode=image.mode,
                exif=exif,
                orientation_applied=orientation not in (None, 1),
            )
    except ImageLoadError:
        raise
    except Exception as exc:  # corrupted / unsupported
        raise ImageLoadError(str(exc)) from exc


def prepare_for_ocr(
    image: Image.Image,
    max_side: int = 2000,
    enhance: bool = True,
) -> tuple[Image.Image, dict[str, Any]]:
    """Return an image sized for OCR plus a description of what changed."""
    meta: dict[str, Any] = {"resized": False, "enhanced": False, "scale": 1.0}
    prepared = image.copy()
    width, height = prepared.size
    longest = max(width, height)
    if max_side and longest > max_side:
        scale = max_side / float(longest)
        prepared = prepared.resize(
            (max(1, int(width * scale)), max(1, int(height * scale))),
            Image.LANCZOS,
        )
        meta.update(resized=True, scale=round(scale, 4))

    if enhance:
        gray = prepared.convert("L")
        stats = ImageStat.Stat(gray)
        if stats.stddev and stats.stddev[0] < 45.0:
            prepared = ImageEnhance.Contrast(prepared).enhance(1.6)
            meta["enhanced"] = True
        if stats.mean and stats.mean[0] < 50:
            gamma = 1.5
            table = [min(255, int(((i / 255.0) ** (1 / gamma)) * 255)) for i in range(256)]
            prepared = prepared.point(table * 3)
            meta["gamma"] = gamma
    return prepared, meta


def make_thumbnail(image: Image.Image, max_side: int = 480) -> Image.Image:
    thumb = image.copy()
    thumb.thumbnail((max_side, max_side), Image.LANCZOS)
    return thumb


_DCT_SIZE = 32
_DCT_MATRIX = [
    [math.cos(math.pi * (2 * n + 1) * k / (2 * _DCT_SIZE)) for n in range(_DCT_SIZE)]
    for k in range(_DCT_SIZE)
]


def _dct_2d(pixels: list[list[float]]) -> list[list[float]]:
    size = _DCT_SIZE
    rows = [
        [sum(_DCT_MATRIX[u][x] * pixels[x][y] for x in range(size)) for y in range(size)]
        for u in range(size)
    ]
    return [
        [sum(rows[u][v] * _DCT_MATRIX[y][v] for v in range(size)) for y in range(size)]
        for u in range(size)
    ]


def perceptual_hash(image: Image.Image) -> str:
    """64-bit DCT perceptual hash, implemented in pure Python.

    The value is a 16-character lowercase hex string so it can be compared with
    :func:`app.evidence.repository.hamming_distance` and split into bands.
    """
    gray = image.convert("L").resize((_DCT_SIZE, _DCT_SIZE), Image.LANCZOS)
    flat = list(gray.getdata())
    pixels = [
        [float(flat[row * _DCT_SIZE + column]) for column in range(_DCT_SIZE)]
        for row in range(_DCT_SIZE)
    ]
    coefficients = _dct_2d(pixels)
    low = [coefficients[row][column] for row in range(8) for column in range(8)]
    median = statistics.median(low)
    value = 0
    for index, coefficient in enumerate(low):
        if coefficient > median:
            value |= 1 << index
    return f"{value:016x}"
