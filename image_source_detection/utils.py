"""Shared helpers: timestamps, vector/hash similarity, CLIP output handling."""

from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Optional, Tuple

import imagehash
import numpy as np
from PIL import Image

from .config import PHASH_BITS

try:
    from PIL.ExifTags import IFD

    EXIF_IFD = IFD.Exif
except Exception:
    EXIF_IFD = 0x8769


def clip_embedding_tensor(features):
    """Projected CLIP image vector from ``get_image_features``.

    transformers 5 returns ``BaseModelOutputWithPooling`` and stores the
    projected embedding on ``pooler_output``. Older releases returned that
    tensor directly.
    """
    pooled = getattr(features, "pooler_output", None)
    if pooled is not None:
        return pooled
    return features


# --- files ---

def replace_file(src: str, dst: str, attempts: int = 20, delay: float = 0.05) -> None:
    """``os.replace`` that retries briefly on PermissionError.

    On Windows, antivirus scanners and the search indexer often hold a file
    that was just written for a moment, so replacing it right away fails
    with "Access is denied". Retrying for about a second is enough.
    """
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)


# --- timestamps ---

def _now() -> datetime:
    return datetime.now()


def _parse_ts(value) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    return _now()


def parse_exif_datetime(raw: str) -> Optional[datetime]:
    text = str(raw).strip().split(".")[0]
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def image_timestamp(image_path: str) -> Tuple[datetime, str]:
    """Prefer EXIF DateTimeOriginal, then file mtime, then now."""
    try:
        with Image.open(image_path) as image:
            exif = image.getexif()
            if exif:
                values = []
                for tag in (36867, 36868, 306):
                    value = exif.get(tag)
                    if value:
                        values.append(value)
                try:
                    ifd = exif.get_ifd(EXIF_IFD)
                    for tag in (36867, 36868, 306):
                        value = ifd.get(tag)
                        if value:
                            values.append(value)
                except Exception:
                    pass
                for raw in values:
                    parsed = parse_exif_datetime(str(raw))
                    if parsed:
                        return parsed, "exif"
    except Exception:
        pass
    try:
        return datetime.fromtimestamp(os.path.getmtime(image_path)), "mtime"
    except OSError:
        return _now(), "now"


# --- similarity ---

def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.clip(np.dot(a, b) / denom, -1.0, 1.0))


def phash_distance(hash_a: str, hash_b: str) -> int:
    return int(imagehash.hex_to_hash(hash_a) - imagehash.hex_to_hash(hash_b))


def hash_similarity(distance: int) -> float:
    return max(0.0, 1.0 - (int(distance) / PHASH_BITS))
