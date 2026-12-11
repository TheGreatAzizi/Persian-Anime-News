#!/usr/bin/env python3
"""Build a local, static-news archive from a public Telegram channel.

Telegram's public /s/ preview is used deliberately: no bot token, login, or
channel-admin permission is required. Only public posts are read.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from copy import deepcopy
from datetime import datetime, timezone
from email.utils import format_datetime
from html import unescape as html_unescape
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup, NavigableString, Tag

from content_rules import deduplicate_posts, is_newsworthy

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "posts.json"
MEDIA_DIR = ROOT / "media"
CHANNEL = os.environ.get("TELEGRAM_CHANNEL", "PersianAnimeNews").strip("@ ")
SITE_URL = os.environ.get("SITE_URL", "https://thegreatazizi.github.io/Persian-Anime-News").rstrip("/")
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_VIDEO_BYTES = 20 * 1024 * 1024
USER_AGENT = (
    "Mozilla/5.0 (compatible; PersianAnimeNewsStaticSite/1.0; "
    "+https://github.com/TheGreatAzizi/Persian-Anime-News)"
)
ALLOWED_MEDIA_HOSTS = ("telesco.pe", "telegram-cdn.org")
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}
CATEGORY_LABELS = {
    "anime": "انیمه",
    "manga": "مانگا",
    "trailer": "تریلر",
    "voice": "صداپیشگان",
}


def request(url: str, *, retries: int = 3, max_bytes: int = MAX_IMAGE_BYTES) -> tuple[bytes, str]:
    """Fetch a URL with a small retry budget and identify its content type."""
    last_error: Exception | None = None
    for attempt in range(retries):
        try:
            req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
            with urlopen(req, timeout=60) as response:  # noqa: S310 - fixed public HTTPS source
                content_type = response.headers.get("Content-Type", "")
                length = response.headers.get("Content-Length")
                if length and int(length) > max_bytes and "text/html" not in content_type:
                    raise ValueError(f"Remote file is larger than {max_bytes} bytes")
                body = response.read(max_bytes + 1)
                if len(body) > max_bytes and "text/html" not in content_type:
                    raise ValueError("Remote file exceeded the download limit")
                return body, response.headers.get_content_type()
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            last_error = exc
            if isinstance(exc, HTTPError) and exc.code in {400, 401, 403, 404, 410}:
                break
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Could not fetch {url}: {last_error}")


def fetch_text(url: str) -> str:
    body, _ = request(url)
    return body.decode("utf-8", errors="replace")


def text_from_html(node: Tag | None) -> str:
    """Preserve Telegram's line breaks without allowing markup into the JSON."""
    if node is None:
        return ""
    parts: list[str] = []
    block_names = {"p", "div", "blockquote", "li", "pre"}

    def walk(current: Tag | NavigableString) -> None:
        if isinstance(current, NavigableString):
            parts.append(str(current))
            return
        if current.name in {"script", "style"}:
            return
        if current.name == "br":
            parts.append("\n")
            return
        is_block = current.name in block_names
        if is_block:
            parts.append("\n")
        for child in current.children:
            walk(child)
        if is_block:
            parts.append("\n")

    walk(node)
    lines = [re.sub(r"[\t \u200e\u200f]+", " ", line).strip() for line in "".join(parts).splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def parse_count(value: str | None) -> int:
    if not value:
        return 0
    match = re.search(r"([\d.,]+)\s*([KkMm]?)", value.replace(",", ""))
    if not match:
        return 0
    try:
        number = float(match.group(1))
    except ValueError:
        return 0
    multiplier = {"K": 1_000, "M": 1_000_000}.get(match.group(2).upper(), 1)
    return int(number * multiplier)


def background_url(node: Tag) -> str | None:
    match = re.search(r"background-image\s*:\s*url\(['\"]?(.*?)['\"]?\)", node.get("style", ""))
    if not match:
        return None
    url = match.group(1).strip()
    return url if url.startswith("https://") else None


def is_hashtag_line(line: str) -> bool:
    probe = line.replace("#️⃣", "").strip(" .•")
    probe = re.sub(r"\s+[.،•·]\s+", " ", probe)
    words = probe.split()
    return bool(words) and all(word.startswith("#") for word in words)


def meaningful_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        without_marks = line.replace("#️⃣", "").replace("📰", "").strip(" .•")
        if without_marks.startswith("@PersianAnimeNews"):
            continue
        if is_hashtag_line(without_marks):
            continue
        lines.append(line)
    return lines


def make_title(text: str, post_id: int) -> str:
    lines = meaningful_lines(text)
    if not lines:
        return f"پست تصویری شمارهٔ {post_id}"
    title = lines[0]
    title = re.sub(r"^[🛑🔸🔹📣📢✨🔥💥❗️•\s]+", "", title).strip()
    # Metadata often continues on the same Telegram line as the headline.
    title = re.split(r"\s+(?=[📆🗓ℹ️🔗])", title, maxsplit=1)[0]
    title = re.sub(r"\s*#️⃣.*$", "", title)
    title = re.sub(r"\s+@[\w_]+.*$", "", title)
    title = re.sub(r"\s+", " ", title).strip()
    if len(title) > 115:
        title = title[:112].rsplit(" ", 1)[0].rstrip(" ،؛:-") + "…"
    return title or f"خبر شمارهٔ {post_id}"


def make_summary(text: str, title: str) -> str:
    lines = meaningful_lines(text)
    candidates = []
    for line in lines[1:]:
        if line.startswith(("ℹ️", "#️⃣", "📰", "@")):
            continue
        clean = re.sub(r"^[📆🎬📖🔸🔹\s]+", "", line).strip()
        if clean and clean not in title:
            candidates.append(clean)
        if len(" ".join(candidates)) >= 220:
            break
    summary = " ".join(candidates) or "برای مشاهدهٔ متن کامل و رسانهٔ این خبر، جزئیات پست را باز کنید."
    if len(summary) > 230:
        summary = summary[:227].rsplit(" ", 1)[0].rstrip(" ،؛:-") + "…"
    return summary


def infer_category(text: str, tags: list[str]) -> tuple[str, str]:
    # Source-labelled lines such as "ℹ️ Manga Mogura Re" must not turn every
    # anime story into a manga story. Classify from the editorial content.
    content_lines = [
        line for line in text.splitlines()
        if not line.strip().startswith(("ℹ️", "🔗", "📰", "@"))
    ]
    searchable = ("\n".join(content_lines) + " " + " ".join(tags)).casefold()
    if any(term in searchable for term in ("#birthday", "#voiceactor", "تولد", "ویس اکتور", "صداپیش")):
        key = "voice"
    elif any(term in searchable for term in ("تریلر", "تیزر", "trailer", "teaser")):
        key = "trailer"
    elif any(term in searchable for term in ("#manga", "#manhwa", "مانگا", "مانهوا", "manga", "manhwa", "webtoon", "وب‌تون")):
        key = "manga"
    else:
        key = "anime"
    return key, CATEGORY_LABELS[key]


def parse_post(message: Tag, channel: str) -> dict[str, Any] | None:
    data_post = message.get("data-post", "")
    match = re.fullmatch(re.escape(channel) + r"/(\d+)", data_post)
    if not match:
        return None
    post_id = int(match.group(1))
    bubble = message.select_one(".tgme_widget_message_bubble") or message
    text_node = bubble.select_one(".tgme_widget_message_text")
    raw_text = text_from_html(text_node)

    tags: list[str] = []
    links: list[dict[str, str]] = []
    seen_links: set[str] = set()
    if text_node:
        for anchor in text_node.select("a[href]"):
            label = anchor.get_text(" ", strip=True)
            if label.startswith("#"):
                tag = label.lstrip("#").strip()
                if tag and tag not in tags:
                    tags.append(tag)
                continue
            href = html_unescape(anchor.get("href", ""))
            if not href.startswith(("https://", "http://")):
                continue
            if href.rstrip("/").casefold() in {
                f"https://t.me/{channel}".casefold(),
                f"http://t.me/{channel}".casefold(),
            }:
                continue
            if href not in seen_links:
                seen_links.add(href)
                links.append({"title": label or href, "url": href})

    # Hashtags written as plain text are searchable too.
    for tag in re.findall(r"(?<!\w)#([\w\u0600-\u06ff_]+)", raw_text):
        if tag not in tags:
            tags.append(tag)

    cleaned_lines = []
    for line in raw_text.splitlines():
        probe = line.replace("#️⃣", "").replace("📰", "").strip(" .•")
        if probe.startswith(f"@{channel}"):
            continue
        if is_hashtag_line(line):
            continue
        cleaned_lines.append(line)
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned_lines)).strip()

    media: list[dict[str, str]] = []
    seen_media: set[str] = set()
    for photo in bubble.select(".tgme_widget_message_photo_wrap[style]"):
        source = background_url(photo)
        if source and source not in seen_media:
            seen_media.add(source)
            media.append({"source": source, "url": source, "kind": "image"})

    video_player = bubble.select_one(".tgme_widget_message_video_player")
    video_thumb = bubble.select_one(".tgme_widget_message_video_thumb[style]")
    if video_thumb:
        source = background_url(video_thumb)
        if source and source not in seen_media:
            media.insert(0, {"source": source, "url": source, "kind": "video"})

    video_node = bubble.select_one("video[src], video source[src]")
    video_source = video_node.get("src", "") if video_node else ""
    duration_node = bubble.select_one(
        ".js-message_video_duration, .tgme_widget_message_video_duration"
    )
    duration = duration_node.get_text(strip=True) if duration_node else ""
    video = {
        "source": video_source if video_source.startswith("https://") else "",
        "url": video_source if video_source.startswith("https://") else "",
        "duration": duration,
    }

    if not text and not media:
        return None
    title = make_title(text, post_id)
    category, category_label = infer_category(raw_text, tags)
    time_node = bubble.select_one(".tgme_widget_message_date time[datetime]")
    published = time_node.get("datetime", "") if time_node else ""
    if not published:
        return None
    views_node = bubble.select_one(".tgme_widget_message_views")
    reactions = 0
    for reaction in bubble.select(".tgme_reaction"):
        count_match = re.search(r"([\d.,]+[KkMm]?)\s*$", reaction.get_text("", strip=True))
        reactions += parse_count(count_match.group(1)) if count_match else 0

    return {
        "id": post_id,
        "url": f"https://t.me/{channel}/{post_id}",
        "title": title,
        "summary": make_summary(text, title),
        "text": text,
        "published_at": published,
        "views": parse_count(views_node.get_text(strip=True) if views_node else "0"),
        "reactions": reactions,
        "category": category,
        "category_label": category_label,
        "tags": tags[:16],
        "links": links[:16],
        "media": media[:12],
        "has_video": video_player is not None,
        "video": video,
    }


def parse_channel_page(html: str, channel: str) -> tuple[dict[str, Any], list[dict[str, Any]], int | None]:
    soup = BeautifulSoup(html, "html.parser")
    title_node = soup.select_one(".tgme_channel_info_header_title")
    description_node = soup.select_one(".tgme_channel_info_description")
    avatar_node = soup.select_one(".tgme_channel_info_header .tgme_page_photo_image img[src]")
    counters: dict[str, str] = {}
    for counter in soup.select(".tgme_channel_info_counter"):
        value = counter.select_one(".counter_value")
        kind = counter.select_one(".counter_type")
        if value and kind:
            counters[kind.get_text(strip=True)] = value.get_text(strip=True)
    info = {
        "name": title_node.get_text(" ", strip=True) if title_node else "انیمه نیوز فارسی",
        "username": channel,
        "url": f"https://t.me/{channel}",
        "description": text_from_html(description_node),
        "subscribers": counters.get("subscribers", ""),
        "avatar": avatar_node.get("src", "") if avatar_node else "",
    }

    posts: list[dict[str, Any]] = []
    seen: set[int] = set()
    for message in soup.select(".js-widget_message[data-post]"):
        post = parse_post(message, channel)
        if post and post["id"] not in seen:
            seen.add(post["id"])
            posts.append(post)
    more = soup.select_one("a.tme_messages_more[data-before]")
    before = None
    if more:
        try:
            before = int(more.get("data-before", ""))
        except (TypeError, ValueError):
            before = None
    return info, posts, before


def scrape(channel: str, pages: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    base_url = f"https://t.me/s/{channel}"
    url = base_url
    visited: set[int] = set()
    channel_info: dict[str, Any] = {}
    collected: dict[int, dict[str, Any]] = {}
    for page_number in range(pages):
        print(f"Reading Telegram page {page_number + 1}/{pages}: {url}")
        html = fetch_text(url)
        info, posts, before = parse_channel_page(html, channel)
        if page_number == 0:
            channel_info = info
        if not posts and page_number == 0:
            raise RuntimeError("No public posts found; Telegram's preview markup may have changed")
        for post in posts:
            collected[post["id"]] = post
        if before is None or before in visited:
            break
        visited.add(before)
        url = f"{base_url}?before={before}"
        time.sleep(0.4)
    return channel_info, list(collected.values())


def load_existing() -> dict[str, Any]:
    if not DATA_FILE.exists():
        return {"posts": []}
    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if isinstance(data.get("posts"), list):
            return data
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Warning: ignoring invalid existing data: {exc}", file=sys.stderr)
    return {"posts": []}


def safe_image_url(url: str) -> bool:
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").casefold()
    return parsed.scheme == "https" and any(
        hostname == host or hostname.endswith("." + host) for host in ALLOWED_MEDIA_HOSTS
    )


def download_image(url: str, destination_without_suffix: Path) -> str | None:
    if not safe_image_url(url):
        print(f"Warning: unexpected media host in {url}; using remote URL", file=sys.stderr)
        return None
    existing = next(
        (path for path in destination_without_suffix.parent.glob(destination_without_suffix.name + ".*")
         if path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file()),
        None,
    )
    if existing:
        return existing.relative_to(ROOT).as_posix()
    try:
        body, content_type = request(url)
    except RuntimeError as exc:
        print(f"Warning: {exc}; using remote image URL", file=sys.stderr)
        return None
    suffix_by_type = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
    }
    suffix = suffix_by_type.get(content_type)
    if suffix is None:
        candidate = Path(urlparse(url).path).suffix.lower()
        suffix = candidate if candidate in IMAGE_EXTENSIONS else ""
    if not suffix:
        print(f"Warning: unsupported image type {content_type} for {url}", file=sys.stderr)
        return None
    destination = destination_without_suffix.with_suffix(suffix)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(body)
    return destination.relative_to(ROOT).as_posix()


def download_video(url: str, destination_without_suffix: Path) -> str | None:
    if not safe_image_url(url):
        print(f"Warning: unexpected video host in {url}; using remote URL", file=sys.stderr)
        return None
    existing = next(
        (path for path in destination_without_suffix.parent.glob(destination_without_suffix.name + ".*")
         if path.suffix.lower() in VIDEO_EXTENSIONS and path.is_file()),
        None,
    )
    if existing:
        return existing.relative_to(ROOT).as_posix()
    try:
        body, content_type = request(url, max_bytes=MAX_VIDEO_BYTES)
    except RuntimeError as exc:
        print(f"Warning: {exc}; using remote video URL", file=sys.stderr)
        return None
    suffix = ".mp4" if content_type in {"video/mp4", "application/octet-stream"} else ""
    if not suffix:
        candidate = Path(urlparse(url).path).suffix.lower()
        suffix = candidate if candidate in VIDEO_EXTENSIONS else ""
    if not suffix:
        print(f"Warning: unsupported video type {content_type} for {url}", file=sys.stderr)
        return None
    destination = destination_without_suffix.with_suffix(suffix)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(body)
    return destination.relative_to(ROOT).as_posix()


def localize_media(posts: list[dict[str, Any]], old_posts: dict[int, dict[str, Any]]) -> None:
    for index, post in enumerate(posts, start=1):
        previous = old_posts.get(post["id"], {})
        previous_media = previous.get("media", [])
        for media_index, item in enumerate(post.get("media", [])):
            # Reuse a previously downloaded image even if Telegram rotated its CDN host.
            if media_index < len(previous_media):
                old_url = previous_media[media_index].get("url", "")
                if old_url and not old_url.startswith(("http://", "https://")) and (ROOT / old_url).is_file():
                    item["url"] = old_url
                    continue
            local = download_image(item["source"], MEDIA_DIR / f"{post['id']}-{media_index}")
            if local:
                item["url"] = local

        # Telegram often exposes a near-black 1 KB placeholder as the video
        # thumbnail. It looks like a broken cover, so prefer the styled
        # no-preview card instead when no usable local frame was downloaded.
        post["media"] = [
            item
            for item in post.get("media", [])
            if item.get("kind") != "video"
            or (
                item.get("url", "")
                and not item["url"].startswith(("http://", "https://"))
                and (ROOT / item["url"]).is_file()
                and (ROOT / item["url"]).stat().st_size >= 2048
            )
        ]

        video = post.get("video") if isinstance(post.get("video"), dict) else {}
        if video:
            previous_video = previous.get("video") if isinstance(previous.get("video"), dict) else {}
            old_video_url = previous_video.get("url", "")
            if old_video_url and not old_video_url.startswith(("http://", "https://")) and (ROOT / old_video_url).is_file():
                video["url"] = old_video_url
            elif video.get("source"):
                local = download_video(video["source"], MEDIA_DIR / f"{post['id']}-video")
                if local:
                    video["url"] = local
                else:
                    video["url"] = video["source"]
        if index % 10 == 0:
            print(f"Localized media for {index}/{len(posts)} posts")


def localize_avatar(channel_info: dict[str, Any], previous_channel: dict[str, Any]) -> None:
    old_avatar = previous_channel.get("avatar", "")
    if old_avatar and not old_avatar.startswith(("http://", "https://")) and (ROOT / old_avatar).is_file():
        channel_info["avatar"] = old_avatar
        return
    source = channel_info.get("avatar", "")
    if source:
        local = download_image(source, ROOT / "assets" / "channel-avatar")
        if local:
            channel_info["avatar"] = local


def prune_media(posts: list[dict[str, Any]]) -> None:
    if not MEDIA_DIR.exists():
        return
    referenced = {
        (ROOT / item["url"]).resolve()
        for post in posts
        for item in post.get("media", [])
        if item.get("url") and not item["url"].startswith(("http://", "https://"))
    }
    referenced.update(
        (ROOT / post["video"]["url"]).resolve()
        for post in posts
        if isinstance(post.get("video"), dict)
        and post["video"].get("url")
        and not post["video"]["url"].startswith(("http://", "https://"))
    )
    for path in MEDIA_DIR.iterdir():
        if path.is_file() and re.fullmatch(r"\d+-(?:\d+|video)\.(?:jpg|jpeg|png|webp|gif|mp4|webm|mov)", path.name, re.I):
            if path.resolve() not in referenced:
                path.unlink()


def write_feed(data: dict[str, Any]) -> None:
    """Write a small RSS feed without requiring another dependency."""
    from xml.etree.ElementTree import Element, SubElement, ElementTree, indent

    channel_info = data["channel"]
    rss = Element("rss", version="2.0")
    channel = SubElement(rss, "channel")
    SubElement(channel, "title").text = channel_info["name"]
    SubElement(channel, "link").text = SITE_URL + "/"
    SubElement(channel, "description").text = channel_info.get("description", "اخبار انیمه و مانگا")
    SubElement(channel, "language").text = "fa"
    for post in data["posts"][:50]:
        item = SubElement(channel, "item")
        article_url = f"{SITE_URL}/news/{int(post['id'])}/"
        SubElement(item, "title").text = post["title"]
        SubElement(item, "link").text = article_url
        SubElement(item, "guid", isPermaLink="true").text = article_url
        SubElement(item, "description").text = post["summary"]
        try:
            published = datetime.fromisoformat(post["published_at"].replace("Z", "+00:00"))
            SubElement(item, "pubDate").text = format_datetime(published)
        except ValueError:
            pass
        SubElement(item, "category").text = post["category_label"]
    tree = ElementTree(rss)
    indent(tree, space="  ")
    tree.write(ROOT / "feed.xml", encoding="utf-8", xml_declaration=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default=CHANNEL, help="Public Telegram channel username")
    parser.add_argument("--pages", type=int, default=3, help="Number of preview pages to read (about 20 posts/page)")
    parser.add_argument("--max-posts", type=int, default=120, help="Maximum archive size kept in the repository")
    parser.add_argument("--no-media", action="store_true", help="Keep Telegram image URLs instead of downloading them")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,31}", args.channel):
        parser.error("Invalid Telegram channel username")
    if args.pages < 1 or args.pages > 100 or args.max_posts < 1 or args.max_posts > 2000:
        parser.error("pages must be 1..100 and max-posts must be 1..2000")

    previous = load_existing()
    try:
        channel_info, fresh_posts = scrape(args.channel, args.pages)
    except Exception as exc:
        if not previous.get("posts"):
            raise
        print(f"Warning: update failed ({exc}); publishing the previous archive", file=sys.stderr)
        return 0

    old_posts = {int(post["id"]): post for post in previous.get("posts", []) if str(post.get("id", "")).isdigit()}
    merged = deepcopy(old_posts)
    for post in fresh_posts:
        merged[post["id"]] = post
    ordered = sorted(merged.values(), key=lambda item: (item.get("published_at", ""), item["id"]), reverse=True)
    newsworthy = [post for post in ordered if is_newsworthy(post)]
    posts = deduplicate_posts(newsworthy)[:args.max_posts]
    removed = len(ordered) - len(posts)
    if removed:
        print(f"Filtered {removed} non-news or duplicate post(s) from the archive")

    if not args.no_media:
        localize_media(posts, old_posts)
        localize_avatar(channel_info, previous.get("channel", {}))
        prune_media(posts)

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    data = {
        "channel": channel_info,
        "generated_at": now,
        "post_count": len(posts),
        "posts": posts,
    }
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = DATA_FILE.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(DATA_FILE)
    write_feed(data)
    print(f"Saved {len(posts)} posts ({len(fresh_posts)} freshly read) to {DATA_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
