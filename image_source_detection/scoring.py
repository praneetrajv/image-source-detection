"""Match rules that decide search hits and repost links."""

from .config import (
    DEFAULT_CLIP_THRESHOLD,
    DEFAULT_LINK_CLIP_THRESHOLD,
    DEFAULT_LINK_COMBINED_THRESHOLD,
    DEFAULT_PHASH_THRESHOLD,
)
from .utils import hash_similarity

def combined_score(clip_sim: float, phash_dist: int) -> float:
    return 0.7 * clip_sim + 0.3 * hash_similarity(phash_dist)


def is_search_match(
    clip_sim: float,
    phash_dist: int,
    clip_threshold: float = DEFAULT_CLIP_THRESHOLD,
    phash_threshold: int = DEFAULT_PHASH_THRESHOLD,
) -> bool:
    return clip_sim >= clip_threshold or int(phash_dist) <= phash_threshold


def is_link_match(
    clip_sim: float,
    phash_dist: int,
    link_clip_threshold: float = DEFAULT_LINK_CLIP_THRESHOLD,
    phash_threshold: int = DEFAULT_PHASH_THRESHOLD,
    link_combined_threshold: float = DEFAULT_LINK_COMBINED_THRESHOLD,
) -> bool:
    dist = int(phash_dist)
    if clip_sim >= link_clip_threshold and dist <= phash_threshold:
        return True
    return combined_score(clip_sim, dist) >= link_combined_threshold
