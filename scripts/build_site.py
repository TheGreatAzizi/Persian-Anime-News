#!/usr/bin/env python3
"""Build the GitHub Pages artifact, including one full page per news item."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from xml.etree.ElementTree import Element, ElementTree, SubElement, indent

import post_page

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "_site"
PUBLIC_FILES = ("index.html", "404.html", "feed.xml", "robots.txt", "manifest.webmanifest", ".nojekyll")
PUBLIC_DIRECTORIES = ("assets", "data", "media")
SITE_URL = os.environ.get("SITE_URL", post_page.DEFAULT_SITE_URL).rstrip("/")


def write_sitemap(posts: list[dict]) -> None:
    urlset = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    home = SubElement(urlset, "url")
    SubElement(home, "loc").text = SITE_URL + "/"
    for post in posts:
        entry = SubElement(urlset, "url")
        SubElement(entry, "loc").text = post_page.page_url(SITE_URL, post)
        published = str(post.get("published_at", ""))[:10]
        if published:
            SubElement(entry, "lastmod").text = published
    tree = ElementTree(urlset)
    indent(tree, space="  ")
    tree.write(DESTINATION / "sitemap.xml", encoding="utf-8", xml_declaration=True)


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

    channel = data.get("channel") or {}
    for post in posts:
        page_directory = DESTINATION / "news" / str(int(post["id"]))
        page_directory.mkdir(parents=True, exist_ok=True)
        (page_directory / "index.html").write_text(
            post_page.render_page(post, posts, channel, SITE_URL),
            encoding="utf-8",
        )
    write_sitemap(posts)
    print(f"Static site built in {DESTINATION} with {len(posts)} posts and {len(posts)} article pages")


if __name__ == "__main__":
    main()
