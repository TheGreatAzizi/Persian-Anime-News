"""Editorial rules for keeping the Telegram archive useful and news-focused.

These rules intentionally run on every update, including already archived
posts, so improving a rule also cleans older entries on the next Action run.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

NEWS_TERMS = (
    "خبر", "تریلر", "تیزر", "معرفی", "ویژوال", "فصل", "قسمت", "پخش", "انتشار",
    "اکران", "تاریخ", "استودیو", "انیمه", "مانگا", "مانهوا", "لایت‌ناول", "اقتباس",
    "فیلم", "سریال", "بازی", "صداپیش", "ویس اکتور", "تولد", "آهنگ", "موسیقی",
    "اوست", "فروش", "رکورد", "همکاری", "بازیگر", "کارگردان", "پروژه", "جلوه",
    "شخصیت", "داستان", "نویسنده", "پارت", "آرک", "ریمیک", "بازگشت",
    "anime", "manga", "manhwa", "trailer", "teaser", "season", "film", "movie",
    "announced", "release", "adaptation", "studio", "visual", "birthday", "episode",
)

# These patterns describe editorial/admin chatter. A post is only rejected when
# it also has no clear news signal, so a real report can still mention an admin.
ADMIN_PATTERNS = (
    re.compile(r"^(?:سلام|درود|وقت بخیر|شب بخیر|صبح بخیر|خسته نباشید)(?:[!،,.\s]|$)", re.I),
    re.compile(r"^(?:خب|خوب|آره|بله|نه|باشه|اوکی|قبول|راستی|آها|اهان|هومم)(?:[!،,.\s]|$)", re.I),
    re.compile(r"^(?:فقط من|فقط من یه|من یه|فکر کنم|به نظر من|یادم رفت|یادت نره)\b", re.I),
    re.compile(r"^(?:ادمین|مدیر)(?:ها|ان| کانال)?\b", re.I),
    re.compile(r"^(?:پست|پیام)\s*(?:ثابت|ادمین|ویژه)\b", re.I),
    re.compile(r"\bpinned (?:a |an |the )?(?:photo|video|message|post|file|poll|audio|document|sticker|gif)\b", re.I),
    re.compile(r"(?:تبلیغات|رپورتاژ|اسپانسر|رفرندوم|کد تخفیف|قرعه.?کشی|جایزه)", re.I),
    re.compile(r"(?:لینک|آیدی)\s*(?:کانال|گروه|تبلیغ)", re.I),
    re.compile(r"(?:نظر|کامنت|پیشنهاد|انتقاد)(?:تون|تان| خود)?\s*(?:رو|را)?\s*(?:بدید|بنویسید|بفرستید|بگید)", re.I),
    re.compile(r"(?:عضو|دنبال|جوین|سابسکرایب)\s*(?:کانال|کانالمون|ما)?\s*(?:بشید|کنید|بدید)?", re.I),
)

ADMIN_EXACT = {
    "سلام", "درود", "خب", "خوب", "باشه", "اوکی", "ok", "okay", "test", "تست",
    "فوری", "خبر فوری", "خبر", "ادامه دارد", "بعداً", "بعدا",
}

TAG_LINE = re.compile(r"^(?:#️⃣|📰|ℹ️|@)\s*")
EMPTY_PUNCTUATION = re.compile(r"[\s.،,؛:!?…\-_•·]+")


def normalize_for_compare(value: str) -> str:
    value = value.casefold()
    value = value.replace("ي", "ی").replace("ك", "ک").replace("‌", " ")
    value = re.sub(r"[\u064B-\u065F\u0670]", "", value)
    value = re.sub(r"[^\w\u0600-\u06ff]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def editorial_text(post: dict[str, Any]) -> str:
    """Text used for classification, without hashtags, source credits and handles."""
    lines = []
    for raw in str(post.get("text") or post.get("title") or "").splitlines():
        line = raw.replace("#️⃣", "").replace("📰", "").strip()
        if not line or line.startswith(("ℹ️", "🔗", f"@{post.get('username', 'PersianAnimeNews')}")):
            continue
        probe = re.sub(r"\s+[.،•·]\s+", " ", line).strip(" .•")
        if probe and all(word.startswith("#") for word in probe.split()):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def has_news_signal(text: str) -> bool:
    folded = text.casefold()
    return any(term.casefold() in folded for term in NEWS_TERMS)


def is_newsworthy(post: dict[str, Any]) -> bool:
    text = editorial_text(post)
    compact = normalize_for_compare(text)
    media = post.get("media") if isinstance(post.get("media"), list) else []
    links = post.get("links") if isinstance(post.get("links"), list) else []
    video = post.get("video") if isinstance(post.get("video"), dict) else {}
    if not compact:
        return False
    if compact in {normalize_for_compare(item) for item in ADMIN_EXACT}:
        return False
    if len(compact) < 12:
        return False

    news_signal = has_news_signal(text)
    # Text-only chatter is not news; a real short news item can still stand
    # on its own when it has an explicit news signal.
    if not media and not links and not (video.get("url") or video.get("source")) and not news_signal:
        return False
    if not news_signal and len(compact) < 95:
        return False
    if not news_signal and any(pattern.search(text) for pattern in ADMIN_PATTERNS):
        return False

    # Pure admin/editorial notes are rejected even if they carry a photo.
    if any(pattern.search(text) for pattern in ADMIN_PATTERNS) and len(compact) < 170:
        return False
    return True


def story_key(post: dict[str, Any]) -> str:
    """Normalize the first sentence so reposts with extra credits collapse."""
    text = editorial_text(post) or str(post.get("title", ""))
    first_sentence = re.split(r"(?<=[.!؟?])\s+", text, maxsplit=1)[0]
    key = normalize_for_compare(first_sentence)
    # A very short first sentence is ambiguous; fall back to the full body.
    if len(key) < 24:
        key = normalize_for_compare(text)
    return key[:220]


def deduplicate_posts(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse cross-posted/copy messages, keeping the richest useful copy."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for post in posts:
        key = story_key(post)
        if not key:
            key = f"post-{post.get('id')}"
        groups[key].append(post)

    selected: list[dict[str, Any]] = []
    for versions in groups.values():
        versions.sort(
            key=lambda post: (
                len(post.get("media") or []) > 0,
                bool((post.get("video") or {}).get("url")),
                len(editorial_text(post)),
                int(post.get("reactions") or 0),
                int(post.get("id") or 0),
            ),
            reverse=True,
        )
        selected.append(versions[0])
    selected.sort(key=lambda post: (post.get("published_at", ""), int(post.get("id") or 0)), reverse=True)
    return selected
