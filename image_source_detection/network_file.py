"""Load a whole network (users, follows, posts, likes) from one JSON file.

File format (paths are relative to the JSON file)::

    {
      "users":   [{"id": "U_bob", "username": "bob", "bio": "optional"}],
      "follows": [["U_alice", "U_bob"]],              # follower, followee
      "posts":   [{"id": "P_1", "user": "U_bob", "image": "images/a.jpg",
                   "caption": "optional", "timestamp": "2026-01-10 09:00:00"}],
      "likes":   [["U_alice", "P_1"]]                 # user, post
    }

Users and posts may be referenced by id or username / id. ``id`` fields are
optional: users default to ``U_<username>``, posts to ``P_<image name>``.
A missing timestamp falls back to the image's EXIF date, then file time.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Callable, Dict, List, Optional

from PIL import Image

from .utils import image_timestamp

Progress = Optional[Callable[[str], None]]


class NetworkFileError(ValueError):
    """The network file is missing, malformed, or refers to unknown things."""


def _pairs(raw, key: str, problems: List[str]) -> List[List[str]]:
    rows = raw.get(key, [])
    if not isinstance(rows, list):
        problems.append(f"'{key}' must be a list of [a, b] pairs")
        return []
    good = []
    for i, row in enumerate(rows):
        if isinstance(row, (list, tuple)) and len(row) == 2:
            good.append([str(row[0]).strip(), str(row[1]).strip()])
        elif isinstance(row, dict) and len(row) == 2:
            good.append([str(v).strip() for v in row.values()])
        else:
            problems.append(f"{key}[{i}]: expected a pair like [\"U_a\", \"U_b\"]")
    return good


def read_network_file(path: str) -> Dict:
    """Parse and check a network file without touching the detector or CLIP.

    Returns users, follows, posts (sorted oldest first, absolute image paths)
    and likes. Raises NetworkFileError listing every problem found.
    """
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        raise NetworkFileError(f"Network file not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise NetworkFileError(f"{os.path.basename(path)} is not valid JSON (line {exc.lineno}): {exc.msg}") from None
    if not isinstance(raw, dict):
        raise NetworkFileError("The network file must contain a JSON object with users / posts lists.")

    base = os.path.dirname(os.path.abspath(path))
    problems: List[str] = []

    users: List[Dict] = []
    user_ref: Dict[str, str] = {}  # id or lowercase username -> id
    for i, row in enumerate(raw.get("users", [])):
        name = str(row.get("username", "")).strip() if isinstance(row, dict) else ""
        if not name:
            problems.append(f"users[{i}]: needs a username")
            continue
        user_id = str(row.get("id") or f"U_{name}").strip()
        if user_id in user_ref or name.lower() in user_ref:
            problems.append(f"users[{i}]: duplicate user '{name}' ({user_id})")
            continue
        user_ref[user_id] = user_id
        user_ref[name.lower()] = user_id
        users.append({"id": user_id, "username": name, "bio": str(row.get("bio", ""))})

    def resolve_user(ref: str, where: str) -> Optional[str]:
        found = user_ref.get(ref) or user_ref.get(ref.lower())
        if not found:
            problems.append(f"{where}: unknown user '{ref}'")
        return found

    posts: List[Dict] = []
    post_ids = set()
    for i, row in enumerate(raw.get("posts", [])):
        where = f"posts[{i}]"
        if not isinstance(row, dict) or not row.get("user") or not row.get("image"):
            problems.append(f"{where}: needs 'user' and 'image'")
            continue
        user_id = resolve_user(str(row["user"]).strip(), where)
        image = os.path.normpath(os.path.join(base, str(row["image"])))
        post_id = str(row.get("id") or f"P_{os.path.splitext(os.path.basename(image))[0]}").strip()
        if post_id in post_ids:
            problems.append(f"{where}: duplicate post id '{post_id}'")
            continue
        post_ids.add(post_id)
        if not os.path.isfile(image):
            problems.append(f"{where}: image not found: {row['image']}")
            continue
        try:
            with Image.open(image) as probe:
                probe.verify()
        except Exception:
            problems.append(f"{where}: not a readable image: {row['image']}")
            continue

        timestamp = None
        if row.get("timestamp"):
            try:
                timestamp = datetime.fromisoformat(str(row["timestamp"]).strip())
            except ValueError:
                problems.append(f"{where}: timestamp must look like 2026-01-10 09:00:00")
        sort_time = timestamp or image_timestamp(image)[0]
        posts.append(
            {
                "id": post_id,
                "user": user_id,
                "image": image,
                "caption": str(row.get("caption", "")),
                "timestamp": timestamp,
                "_sort": sort_time,
            }
        )

    follows = []
    for follower, followee in _pairs(raw, "follows", problems):
        a, b = resolve_user(follower, "follows"), resolve_user(followee, "follows")
        if a and b:
            follows.append((a, b))

    likes = []
    for user, post in _pairs(raw, "likes", problems):
        uid = resolve_user(user, "likes")
        if post not in post_ids:
            problems.append(f"likes: unknown post '{post}'")
        elif uid:
            likes.append((uid, post))

    if not users and not problems:
        problems.append("the file has no users")
    if problems:
        raise NetworkFileError("Problems in network file:\n- " + "\n- ".join(problems))

    posts.sort(key=lambda p: p["_sort"])  # older posts first, so reposts can link back to them
    return {"users": users, "follows": follows, "posts": posts, "likes": likes}


def load_network_file(detector, path: str, reset: bool = False, progress: Progress = None) -> Dict:
    """Add every user, follow, post and like from ``path`` to ``detector``.

    With ``reset=True`` the current network is wiped first. Without it, ids or
    usernames that already exist are reported instead of overwritten.
    """
    net = read_network_file(path)
    say = progress or (lambda _msg: None)

    if not reset:
        existing_names = {u["username"].lower() for u in detector.users()}
        clashes = [u["username"] for u in net["users"] if u["id"] in detector.graph or u["username"].lower() in existing_names]
        clashes += [p["id"] for p in net["posts"] if p["id"] in detector.graph]
        if clashes:
            raise NetworkFileError(
                "These users/posts already exist: " + ", ".join(clashes) + ". Reset the database first or use reset=True."
            )
    if not detector.clip_ready:
        say("Loading CLIP...")
        detector.load_clip()
    if reset:
        detector.reset()

    for user in net["users"]:
        detector.add_user(user["username"], user["bio"], user_id=user["id"])
    for follower, followee in net["follows"]:
        detector.follow(follower, followee)

    linked: Dict[str, str] = {}
    total = len(net["posts"])
    for n, post in enumerate(net["posts"], start=1):
        say(f"Encoding post {n}/{total}: {os.path.basename(post['image'])}")
        post_id, source = detector.add_post(
            post["user"], post["image"], post["caption"], post_id=post["id"], timestamp=post["timestamp"]
        )
        if source:
            linked[post_id] = source
    for user, post in net["likes"]:
        detector.like(user, post)

    return {
        "users": len(net["users"]),
        "follows": len(net["follows"]),
        "posts": total,
        "likes": len(net["likes"]),
        "linked": linked,
    }
