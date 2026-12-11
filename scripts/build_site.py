#!/usr/bin/env python3
"""Copy only public site files into the GitHub Pages artifact."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "_site"
PUBLIC_FILES = ("index.html", "404.html", "feed.xml", "robots.txt", "manifest.webmanifest", ".nojekyll")
PUBLIC_DIRECTORIES = ("assets", "data", "media")


def main() -> None:
    data = json.loads((ROOT / "data" / "posts.json").read_text(encoding="utf-8"))
    posts = data.get("posts")
    if not isinstance(posts, list) or not posts:
        raise SystemExit("data/posts.json contains no posts; refusing to publish an empty site")
    required = {"id", "title", "url", "published_at", "text", "media"}
    for post in posts:
        missing = required.difference(post)
        if missing:
            raise SystemExit(f"Post {post.get('id', '?')} is missing: {', '.join(sorted(missing))}")

    if DESTINATION.exists():
        shutil.rmtree(DESTINATION)
    DESTINATION.mkdir()
    for name in PUBLIC_FILES:
        source = ROOT / name
        if source.exists():
            shutil.copy2(source, DESTINATION / name)
    for name in PUBLIC_DIRECTORIES:
        source = ROOT / name
        if source.exists():
            shutil.copytree(source, DESTINATION / name)
    print(f"Static site built in {DESTINATION} with {len(posts)} posts")


if __name__ == "__main__":
    main()
