import json
import os
import tempfile
import unittest

import numpy as np

from image_source_detection import ImageSourceDetector
from image_source_detection.config import SAMPLE_NETWORK, SAMPLES_DIR
from image_source_detection.network_file import NetworkFileError, load_network_file, read_network_file

# Stand-in CLIP vectors: every edit of a scene points the same way.
SCENE_VECTORS = {
    "sunset": np.array([1.0, 0.0, 0.0], dtype=np.float32),
    "city": np.array([0.0, 1.0, 0.0], dtype=np.float32),
    "forest": np.array([0.0, 0.0, 1.0], dtype=np.float32),
}


def fake_clip(image_path):
    name = os.path.basename(image_path)
    for scene, vector in SCENE_VECTORS.items():
        if scene in name:
            return vector
    raise AssertionError(f"no stub vector for {name}")


class NetworkFileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.detector = ImageSourceDetector(data_dir=os.path.join(self.tmp.name, "data"))
        self.detector.clip_ready = True
        self.detector.get_clip_embedding = fake_clip

    def write(self, payload) -> str:
        path = os.path.join(self.tmp.name, "net.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle)
        return path

    def test_shipped_sample_network_is_valid(self):
        net = read_network_file(SAMPLE_NETWORK)
        self.assertEqual(len(net["users"]), 6)
        self.assertEqual(len(net["posts"]), 6)
        stamps = [p["timestamp"] for p in net["posts"]]
        self.assertEqual(stamps, sorted(stamps))
        for post in net["posts"]:
            self.assertTrue(os.path.isfile(post["image"]), post["image"])

    def test_sample_network_loads_and_traces(self):
        summary = load_network_file(self.detector, SAMPLE_NETWORK, reset=True)
        self.assertEqual((summary["users"], summary["posts"], summary["likes"]), (6, 6, 4))
        self.assertEqual(summary["linked"].get("P_sunset_alice"), "P_sunset_bob")
        result = self.detector.trace_source(post_id="P_sunset_dave")
        self.assertEqual(result.origin.post_id, "P_sunset_bob")
        self.assertEqual(result.path[0], "P_sunset_bob")
        self.assertEqual(self.detector.trace_source(post_id="P_city_erin").origin.post_id, "P_city_carol")
        self.assertEqual(self.detector.trace_source(post_id="P_forest_frank").origin.post_id, "P_forest_frank")

    def test_usernames_and_default_ids(self):
        path = self.write(
            {
                "users": [{"username": "bob"}, {"username": "alice"}],
                "follows": [["alice", "bob"]],
                "posts": [
                    {"user": "bob", "image": os.path.join(SAMPLES_DIR, "images", "sunset_original.jpg"),
                     "timestamp": "2026-01-01 09:00:00"},
                ],
                "likes": [["alice", "P_sunset_original"]],
            }
        )
        load_network_file(self.detector, path)
        self.assertIn("U_bob", self.detector.graph)
        self.assertEqual(self.detector.post_author("P_sunset_original"), "U_bob")
        self.assertTrue(self.detector._has_typed_edge("U_alice", "U_bob", "follows"))

    def test_every_problem_is_reported(self):
        path = self.write(
            {
                "users": [{"username": "bob"}, {"username": "Bob"}],
                "follows": [["bob", "ghost"]],
                "posts": [{"user": "bob", "image": "missing.jpg"}],
                "likes": [["bob", "P_nope"]],
            }
        )
        with self.assertRaises(NetworkFileError) as ctx:
            read_network_file(path)
        message = str(ctx.exception)
        for fragment in ("duplicate user", "unknown user 'ghost'", "image not found", "unknown post 'P_nope'"):
            self.assertIn(fragment, message)

    def test_bad_json_is_explained(self):
        path = os.path.join(self.tmp.name, "broken.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"users": [}')
        with self.assertRaisesRegex(NetworkFileError, "not valid JSON"):
            read_network_file(path)

    def test_existing_ids_need_reset(self):
        load_network_file(self.detector, SAMPLE_NETWORK, reset=True)
        with self.assertRaisesRegex(NetworkFileError, "already exist"):
            load_network_file(self.detector, SAMPLE_NETWORK)
        summary = load_network_file(self.detector, SAMPLE_NETWORK, reset=True)
        self.assertEqual(summary["posts"], 6)
        self.assertEqual(len(self.detector.posts()), 6)


class ReplaceFileTests(unittest.TestCase):
    def test_retries_while_target_is_locked(self):
        from unittest import mock

        from image_source_detection import utils

        real_replace = os.replace
        calls = []

        def flaky(src, dst):
            calls.append(dst)
            if len(calls) < 3:
                raise PermissionError("[WinError 5] Access is denied")
            real_replace(src, dst)

        with tempfile.TemporaryDirectory() as tmp:
            src, dst = os.path.join(tmp, "a.tmp"), os.path.join(tmp, "a.json")
            with open(src, "w") as handle:
                handle.write("{}")
            with mock.patch.object(utils.os, "replace", side_effect=flaky):
                utils.replace_file(src, dst, delay=0)
            self.assertEqual(len(calls), 3)
            self.assertTrue(os.path.isfile(dst))


if __name__ == "__main__":
    unittest.main()
