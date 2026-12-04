"""Tunable constants and default filesystem locations."""

import os

CLIP_MODEL_ID = "openai/clip-vit-base-patch32"
DEFAULT_CLIP_THRESHOLD = 0.85
DEFAULT_LINK_CLIP_THRESHOLD = 0.90
DEFAULT_PHASH_THRESHOLD = 5
DEFAULT_LINK_COMBINED_THRESHOLD = 0.88
PHASH_BITS = 64

# data/ lives at the project root, one level above this package.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA_DIR = os.path.join(PROJECT_ROOT, "data")

# Ready-made demo network shipped with the repo.
SAMPLES_DIR = os.path.join(PROJECT_ROOT, "samples")
SAMPLE_NETWORK = os.path.join(SAMPLES_DIR, "network.json")
