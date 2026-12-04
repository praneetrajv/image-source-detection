"""Image source detection: CLIP + pHash + NetworkX provenance tracing."""

from .detector import ImageSourceDetector, Match, TraceResult
from .scoring import combined_score, is_link_match, is_search_match
from .utils import (
    clip_embedding_tensor,
    cosine_similarity,
    hash_similarity,
    image_timestamp,
    parse_exif_datetime,
    phash_distance,
)

__all__ = [
    "ImageSourceDetector",
    "Match",
    "TraceResult",
    "clip_embedding_tensor",
    "combined_score",
    "cosine_similarity",
    "hash_similarity",
    "image_timestamp",
    "is_link_match",
    "is_search_match",
    "parse_exif_datetime",
    "phash_distance",
]
