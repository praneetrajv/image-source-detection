"""Command-line tools, for people who prefer a terminal to the GUI.

    python -m image_source_detection check  samples/network.json
    python -m image_source_detection load   samples/network.json --reset
    python -m image_source_detection list
    python -m image_source_detection trace  samples/queries/query_sunset_screenshot.jpg
    python -m image_source_detection trace  P_sunset_dave

Add --data-dir DIR to keep a separate database (default: data/).
"""

from __future__ import annotations

import argparse
import os
import sys

from .config import DEFAULT_DATA_DIR
from .network_file import NetworkFileError, load_network_file, read_network_file


def _detector(args):
    from .detector import ImageSourceDetector

    return ImageSourceDetector(data_dir=args.data_dir)


def cmd_check(args) -> int:
    net = read_network_file(args.file)
    print(f"OK: {len(net['users'])} users, {len(net['follows'])} follows, {len(net['posts'])} posts, {len(net['likes'])} likes")
    return 0


def cmd_load(args) -> int:
    detector = _detector(args)
    summary = load_network_file(detector, args.file, reset=args.reset, progress=print)
    print(
        f"Loaded {summary['users']} users, {summary['follows']} follows, "
        f"{summary['posts']} posts, {summary['likes']} likes into {args.data_dir}"
    )
    for post_id, source in summary["linked"].items():
        print(f"  repost link: {post_id} -> {source}")
    return 0


def cmd_list(args) -> int:
    detector = _detector(args)
    users = detector.users()
    posts = detector.posts()
    print(f"{len(users)} users, {len(posts)} posts in {args.data_dir}\n")
    for post in posts:
        repost = f"  (repost of {post['repost_of']})" if post["repost_of"] else ""
        print(f"{post['id']:<20} {post['username']:<12} {post['timestamp'][:19]}{repost}")
    return 0


def cmd_trace(args) -> int:
    detector = _detector(args)
    if os.path.isfile(args.target):
        result = detector.trace_source(image_path=args.target)
    else:
        result = detector.trace_source(post_id=args.target)
    if result.origin:
        o = result.origin
        print(f"Origin : {o.post_id} by {o.username} ({o.timestamp.isoformat(sep=' ', timespec='seconds')})")
        print(f"Path   : {' -> '.join(result.path)}")
    print(f"\n{result.reasoning}\n")
    if result.matches:
        print(f"{'post':<20} {'user':<12} {'CLIP':>6} {'pHash':>6} {'combined':>9}")
        for m in result.matches:
            print(f"{m.post_id:<20} {m.username:<12} {m.clip_similarity:6.3f} {m.phash_distance:6d} {m.combined:9.3f}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m image_source_detection", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default=DEFAULT_DATA_DIR, help="database folder (default: data/)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="validate a network file (no CLIP needed)")
    p.add_argument("file")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("load", help="load a network file into the database")
    p.add_argument("file")
    p.add_argument("--reset", action="store_true", help="wipe the current database first")
    p.set_defaults(func=cmd_load)

    p = sub.add_parser("list", help="show users and posts in the database")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("trace", help="trace an image file or a post id back to its likely origin")
    p.add_argument("target", help="path to an image, or a post id such as P_sunset_dave")
    p.set_defaults(func=cmd_trace)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (NetworkFileError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
