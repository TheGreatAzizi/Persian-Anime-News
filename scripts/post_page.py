"""Render the static, individually addressable article pages."""

from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

DEFAULT_SITE_URL = "https://thegreatazizi.github.io/Persian-Anime-News"


def esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def page_url(site_url: str, post: dict[str, Any]) -> str:
    return f"{site_url.rstrip('/')}/news/{int(post['id'])}/"


def media_url(site_url: str, value: str) -> str:
    if value.startswith(("https://", "http://")):
        return value
    return f"{site_url.rstrip('/')}/{quote(value, safe='/')}"


def relative_media(value: str) -> str:
    if value.startswith(("https://", "http://")):
        return value
    return "../../" + quote(value, safe="/")


def article_body(post: dict[str, Any]) -> str:
    text = str(post.get("text") or post.get("summary") or "")
    lines = text.splitlines()
    if lines and post.get("title"):
        first = lines[0].replace("🛑", "").strip()
        title = str(post["title"]).strip()
        title_probe = title.rstrip("…").strip()
        if first and (
            first.startswith(title_probe)
            or title_probe.startswith(first)
            or first[:70] == title_probe[:70]
        ):
            lines = lines[1:]
            while lines and not lines[0].strip():
                lines.pop(0)
    blocks = []
    for paragraph in "\n".join(lines).split("\n\n"):
        cleaned = paragraph.strip()
        if cleaned:
            blocks.append(f"<p dir=\"auto\">{esc(cleaned)}</p>")
    return "\n".join(blocks)


def related_posts(post: dict[str, Any], posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    others = [item for item in posts if int(item["id"]) != int(post["id"])]
    same = [item for item in others if item.get("category") == post.get("category")]
    rest = [item for item in others if item not in same]
    return (same + rest)[:3]


def related_card(site_url: str, post: dict[str, Any]) -> str:
    media = post.get("media") or []
    image = ""
    if media:
        image = f'<img src="{esc(relative_media(media[0]["url"]))}" alt="" loading="lazy" width="640" height="360">'
    return f"""
      <a class="related-card" href="../{int(post['id'])}/">
        <span class="related-image">{image}</span>
        <span class="related-content">
          <span class="related-category">{esc(post.get('category_label'))}</span>
          <strong dir="auto">{esc(post.get('title'))}</strong>
          <time datetime="{esc(post.get('published_at'))}" data-date="{esc(post.get('published_at'))}">{esc(str(post.get('published_at', ''))[:10])}</time>
        </span>
      </a>"""


def render_page(post: dict[str, Any], posts: list[dict[str, Any]], channel: dict[str, Any], site_url: str) -> str:
    title = str(post.get("title", "خبر انیمه"))
    summary = str(post.get("summary", "اخبار انیمه و مانگا"))
    media = post.get("media") or []
    video = post.get("video") or {}
    canonical = page_url(site_url, post)
    image_value = media[0]["url"] if media else ""
    image = media_url(site_url, image_value) if image_value else ""
    published = post.get("published_at", "")
    try:
        published_display = datetime.fromisoformat(str(published).replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except ValueError:
        published_display = str(published)[:10]

    cover_html = ""
    if video.get("url"):
        poster_img = f'<img src="{esc(relative_media(image_value))}" alt="پیش‌نمایش ویدیو: {esc(title)}" width="1200" height="675" fetchpriority="high">' if image_value else ""
        cover_html = f"""
        <figure class="article-cover video-cover">
          {poster_img}
          <a class="video-telegram-button" href="{esc(post.get('url'))}" target="_blank" rel="noopener noreferrer">
            <svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>
            تماشای ویدیو در تلگرام
          </a>
          <figcaption>ویدیو در مخزن ذخیره نمی‌شود؛ برای تماشا به پست تلگرام بروید.</figcaption>
        </figure>"""
    elif image:
        cover_html = f"""
        <figure class="article-cover">
          <img src="{esc(relative_media(image_value))}" alt="تصویر خبر: {esc(title)}" width="1200" height="675" fetchpriority="high">
        </figure>"""
    else:
        cover_html = f"""
        <figure class="article-cover no-cover">
          <span aria-hidden="true">アニメ</span>
          <figcaption>تصویر این پست در وب عمومی تلگرام در دسترس نیست.</figcaption>
        </figure>"""

    gallery = ""
    if len(media) > 1:
        thumbs = []
        for index, item in enumerate(media[1:], start=2):
            thumbs.append(
                f'<a href="{esc(relative_media(item["url"]))}" target="_blank" rel="noopener">'
                f'<img src="{esc(relative_media(item["url"]))}" alt="تصویر {index} خبر {esc(title)}" loading="lazy" width="480" height="480"></a>'
            )
        gallery = f'<section class="article-gallery" aria-label="تصاویر بیشتر خبر"><h2>تصاویر این خبر</h2><div>{"".join(thumbs)}</div></section>'

    sources = ""
    if post.get("links"):
        source_links = "".join(
            f'<a href="{esc(item["url"])}" target="_blank" rel="noopener noreferrer">{esc(item.get("title") or item["url"])}'
            f'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M14 3h7v7M10 14 21 3M21 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5"/></svg></a>'
            for item in post["links"]
            if str(item.get("url", "")).startswith(("https://", "http://"))
        )
        if source_links:
            sources = f'<section class="article-sources"><h2>منابع و لینک‌های مرتبط</h2>{source_links}</section>'

    tags = ""
    if post.get("tags"):
        tags = '<div class="article-tags" aria-label="برچسب‌های خبر">' + "".join(
            f'<a href="../../?q={quote("#" + str(tag), safe="")}#news">#{esc(tag)}</a>' for tag in post["tags"][:16]
        ) + "</div>"

    video_note = ""
    if post.get("has_video") and not video.get("url"):
        duration = f" ({esc(video.get('duration'))})" if video.get("duration") else ""
        video_note = f"""
        <div class="video-unavailable">
          <span aria-hidden="true">▶</span>
          <div><strong>نسخهٔ کامل تریلر در وب عمومی تلگرام قابل دریافت نیست{duration}.</strong>
          <p>برای تماشای ویدیو، پست اصلی کانال را باز کنید.</p></div>
          <a href="{esc(post.get('url'))}" target="_blank" rel="noopener noreferrer">تماشا در تلگرام</a>
        </div>"""

    related = "".join(related_card(site_url, item) for item in related_posts(post, posts))
    channel_name = str(channel.get("name") or "انیمه نیوز فارسی").split("|", 1)[0].strip()
    channel_url = channel.get("url") or "https://t.me/PersianAnimeNews"
    avatar = relative_media(channel.get("avatar") or "assets/favicon.svg")
    word_count = len(str(post.get("text", "")).split())
    read_minutes = max(2, round(word_count / 180))

    article_ld = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": title,
        "description": summary,
        "datePublished": published,
        "dateModified": published,
        "inLanguage": "fa-IR",
        "mainEntityOfPage": canonical,
        "author": {"@type": "Organization", "name": channel_name, "url": channel_url},
        "publisher": {"@type": "Organization", "name": channel_name, "url": channel_url},
        "articleSection": post.get("category_label"),
        "keywords": post.get("tags", []),
    }
    if image:
        article_ld["image"] = [image]
    ld_json = json.dumps(article_ld, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

    return f"""<!doctype html>
<html lang="fa" dir="rtl" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} | {esc(channel_name)}</title>
  <meta name="description" content="{esc(summary[:180])}">
  <meta name="theme-color" content="#f6f7fc">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="article">
  <meta property="og:locale" content="fa_IR">
  <meta property="og:site_name" content="{esc(channel_name)}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(summary[:200])}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="article:published_time" content="{esc(published)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(summary[:200])}">
  {f'<meta property="og:image" content="{esc(image)}"><meta name="twitter:image" content="{esc(image)}">' if image else ''}
  <link rel="icon" href="../../assets/favicon.svg" type="image/svg+xml">
  <link rel="alternate" type="application/rss+xml" title="خوراک اخبار" href="../../feed.xml">
  <link rel="preload" href="../../assets/fonts/Vazirmatn.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="stylesheet" href="../../assets/styles.css">
  <link rel="stylesheet" href="../../assets/post.css">
  <script>
    try {{
      const saved = localStorage.getItem('anime-news-theme');
      document.documentElement.dataset.theme = saved || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    }} catch (_) {{}}
  </script>
  <script type="application/ld+json">{ld_json}</script>
</head>
<body class="article-page">
  <a class="skip-link" href="#article-main">رفتن به متن خبر</a>
  <div class="reading-progress" id="reading-progress" aria-hidden="true"></div>
  <header class="article-header">
    <div class="container article-header-inner">
      <a class="article-brand" href="../../">
        <img src="{esc(avatar)}" alt="" width="44" height="44">
        <span><strong>انیمه نیوز <em>فارسی</em></strong><small>اخبار انیمه و مانگا</small></span>
      </a>
      <nav aria-label="ناوبری صفحهٔ خبر">
        <a href="../../#news">آخرین اخبار</a>
        <a href="../../#popular">پربازدیدها</a>
      </nav>
      <div class="article-actions">
        <button type="button" id="bookmark-button" class="page-icon-button" aria-label="نشان‌کردن خبر" data-post-id="{int(post['id'])}">
          <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M6 4.8A1.8 1.8 0 0 1 7.8 3h8.4A1.8 1.8 0 0 1 18 4.8V21l-6-3.8L6 21Z"/></svg>
        </button>
        <button type="button" id="theme-button" class="page-icon-button" aria-label="تغییر حالت روشن و تاریک">
          <svg class="theme-sun" aria-hidden="true" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.42-1.42M17.66 6.34l1.41-1.41"/></svg>
          <svg class="theme-moon" aria-hidden="true" viewBox="0 0 24 24"><path d="M20.7 14.1A8.5 8.5 0 0 1 9.9 3.3 8.5 8.5 0 1 0 20.7 14.1Z"/></svg>
        </button>
        <a class="article-channel-link" href="{esc(channel_url)}" target="_blank" rel="noopener noreferrer">کانال تلگرام</a>
      </div>
    </div>
  </header>

  <main id="article-main">
    <div class="container article-shell">
      <nav class="breadcrumbs" aria-label="مسیر صفحه">
        <a href="../../">خانه</a><span>/</span>
        <a href="../../#news">{esc(post.get('category_label'))}</a><span>/</span>
        <span aria-current="page">این خبر</span>
      </nav>

      <article>
        <header class="article-heading">
          <div class="article-category-row">
            <span>{esc(post.get('category_label'))}</span>
            <time datetime="{esc(published)}" data-date="{esc(published)}">{esc(published_display)}</time>
          </div>
          <h1 dir="auto">{esc(title)}</h1>
          <p class="article-lead">{esc(summary)}</p>
          <div class="article-byline">
            <span class="byline-avatar"><img src="{esc(avatar)}" alt="" width="40" height="40"></span>
            <span><strong>{esc(channel_name)}</strong><small>خبرگزاری انیمه و مانگا</small></span>
            <span class="byline-dot"></span>
            <span><svg aria-hidden="true" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg><b data-reading-time="{read_minutes}">{read_minutes}</b> دقیقه مطالعه</span>
            <span><svg aria-hidden="true" viewBox="0 0 24 24"><path d="M2.5 12s3.5-7 9.5-7 9.5 7 9.5 7-3.5 7-9.5 7-9.5-7-9.5-7Z"/><circle cx="12" cy="12" r="3"/></svg><b>{int(post.get('views') or 0):,}</b> بازدید تلگرام</span>
          </div>
        </header>

        {cover_html}

        <div class="article-layout">
          <aside class="share-rail" aria-label="اشتراک‌گذاری خبر">
            <span>اشتراک</span>
            <button type="button" id="share-button" aria-label="اشتراک‌گذاری این خبر"><svg aria-hidden="true" viewBox="0 0 24 24"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 10.5 6.8-4M8.6 13.5l6.8 4"/></svg></button>
            <button type="button" id="copy-button" aria-label="کپی لینک خبر"><svg aria-hidden="true" viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg></button>
            <a href="{esc(post.get('url'))}" target="_blank" rel="noopener noreferrer" aria-label="مشاهدهٔ پست اصلی در تلگرام"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg></a>
          </aside>

          <div class="article-main">
            {video_note}
            <div class="article-text" dir="auto">
              {article_body(post) or f'<p>{esc(summary)}</p>'}
            </div>
            {gallery}
            {sources}
            {tags}
            <div class="article-disclaimer">
              <strong>دربارهٔ این خبر</strong>
              <p>این صفحه نسخهٔ وب خبر منتشرشده در کانال عمومی انیمه نیوز فارسی است. متن و تصویر متعلق به صاحبان اصلی محتواست و منبع اصلی در بالای همین صفحه لینک شده است.</p>
            </div>
            <a class="article-telegram-cta" href="{esc(post.get('url'))}" target="_blank" rel="noopener noreferrer">
              <svg aria-hidden="true" viewBox="0 0 24 24"><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>
              <span><small>بحث و واکنش کاربران</small><strong>این خبر را در تلگرام ببینید</strong></span>
              <svg class="cta-arrow" aria-hidden="true" viewBox="0 0 24 24"><path d="M20 12H4M10 6l-6 6 6 6"/></svg>
            </a>
          </div>
        </div>
      </article>

      <section class="related-section" aria-labelledby="related-title">
        <div class="related-heading"><div><span>ادامهٔ مطالعه</span><h2 id="related-title">خبرهای مرتبط</h2></div><a href="../../#news">همهٔ خبرها <span aria-hidden="true">←</span></a></div>
        <div class="related-grid">{related}</div>
      </section>
    </div>
  </main>

  <footer class="site-footer">
    <div class="container footer-top">
      <div class="footer-brand">
        <a class="brand" href="../../">
          <span class="brand-avatar"><img src="../../assets/favicon.svg" alt="" width="44" height="44"></span>
          <span class="brand-copy"><strong>انیمه نیوز <em>فارسی</em></strong><small>اخبار انیمه و مانگا، به زبان فارسی</small></span>
        </a>
        <p>تازه‌ترین خبرهای انیمه و مانگا را اینجا بخوانید.<br>همهٔ خبرها از کانال عمومی انیمه نیوز فارسی منتشر می‌شود.</p>
      </div>
      <div class="footer-links"><h3>بخش‌ها</h3><a href="../../#news">آخرین اخبار</a><a href="../../#popular">پربازدیدترین‌ها</a><a href="../../feed.xml" target="_blank" rel="noopener">خوراک RSS</a></div>
      <div class="footer-links"><h3>همراه شوید</h3><a href="https://t.me/PersianAnimeNews" target="_blank" rel="noopener noreferrer">کانال تلگرام</a><a href="https://www.youtube.com/@AziziWC" target="_blank" rel="noopener noreferrer">یوتیوب Azizi’s Warm Corner</a></div>
      <a class="footer-telegram" href="https://t.me/PersianAnimeNews" target="_blank" rel="noopener noreferrer"><span>خبر بعدی را زودتر بخوانید<strong>عضویت در تلگرام</strong></span></a>
    </div>
    <div class="container footer-bottom"><p>© <span id="current-year"></span> انیمه نیوز فارسی؛ حقوق محتوا برای صاحبان اصلی آن محفوظ است.</p><span>برای انیمه‌بازهای فارسی‌زبان</span></div>
  </footer>
  <div class="toast" id="toast" role="status" aria-live="polite"></div>
  <script src="../../assets/post.js" defer></script>
</body>
</html>
"""
