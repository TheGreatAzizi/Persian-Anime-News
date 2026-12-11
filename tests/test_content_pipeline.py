from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from content_rules import deduplicate_posts, is_newsworthy  # noqa: E402
from post_page import render_page  # noqa: E402

CHANNEL = {
    "name": "انیمه نیوز فارسی",
    "url": "https://t.me/PersianAnimeNews",
    "avatar": "assets/channel-avatar.jpg",
}


def make_post(post_id: int, title: str, text: str = "", *, media: bool = False, video: bool = False) -> dict:
    post = {
        "id": post_id,
        "url": f"https://t.me/PersianAnimeNews/{post_id}",
        "title": title,
        "summary": title,
        "text": text or title,
        "published_at": "2026-12-10T12:00:00+00:00",
        "views": 100,
        "reactions": 2,
        "category": "anime",
        "category_label": "انیمه",
        "tags": ["anime"],
        "links": [],
        "media": [{"source": "https://cdn4.telesco.pe/file/a.jpg", "url": "media/1-0.jpg", "kind": "image"}] if media else [],
        "has_video": video,
    }
    if video:
        post["video"] = {
            "source": "https://cdn4.telesco.pe/file/video.mp4",
            "url": "media/1-video.mp4",
            "duration": "1:30",
        }
    return post


class ContentFilterTests(unittest.TestCase):
    def test_admin_chatter_is_not_news(self) -> None:
        self.assertFalse(is_newsworthy(make_post(1, "فقط من یه 4 روز قبل بود", media=True)))
        self.assertFalse(is_newsworthy(make_post(2, "سلام بچه‌ها، خوبید؟")))
        self.assertFalse(is_newsworthy(make_post(3, "فوری")))

    def test_news_and_birthday_posts_are_kept(self) -> None:
        self.assertTrue(is_newsworthy(make_post(
            4,
            "تریلر فصل دوم انیمه نمونه منتشر شد!",
            "تریلر فصل دوم انیمه نمونه منتشر شد!\n📆 زمان پخش: زمستان",
            media=True,
            video=True,
        )))
        self.assertTrue(is_newsworthy(make_post(
            5,
            "امروز ۱۰ دسامبر، تولد یکی از ویس اکتورهای محبوب است.",
            "امروز ۱۰ دسامبر، تولد یکی از ویس اکتورهای محبوب است.\n🔸 تولد ۴۱ سالگی Emi Nitta",
            media=True,
        )))

    def test_reposts_are_collapsed_and_richer_copy_wins(self) -> None:
        without_media = make_post(
            10,
            "امروز ۵ دسامبر، تولد Lelouch Lamperouge از انیمه Code Geass است!",
            "امروز ۵ دسامبر، تولد Lelouch Lamperouge از انیمه Code Geass است! 🎂🎉\n"
            "💐 تولدت مبارک Lelouch! ♟️ #Birthday #anime",
        )
        with_media = make_post(
            11,
            "امروز ۵ دسامبر، تولد Lelouch Lamperouge از انیمه Code Geass است!",
            "امروز ۵ دسامبر، تولد Lelouch Lamperouge از انیمه Code Geass است! 🎂🎉\n"
            "💐 تولدت مبارک Lelouch! ♟️",
            media=True,
        )
        selected = deduplicate_posts([without_media, with_media])
        self.assertEqual([post["id"] for post in selected], [11])

    def test_different_dates_are_not_collapsed(self) -> None:
        first = make_post(20, "امروز ۹ دسامبر ، تولد یکی از ویس اکتور های خوش صدامون هست. 🎉❤️")
        second = make_post(21, "امروز ۱۰ دسامبر ، تولد یکی از ویس اکتور های خوش صدامون هست. 🎉❤️")
        self.assertEqual(len(deduplicate_posts([first, second])), 2)


class ArticlePageTests(unittest.TestCase):
    def test_article_has_canonical_metadata_and_telegram_video_button(self) -> None:
        post = make_post(
            7166,
            "تریلر جدید انیمه نمونه منتشر شد.",
            "تریلر جدید انیمه نمونه منتشر شد.\n📆 زمان پخش: ۲۰۲۷\nℹ️ منبع خبر",
            media=True,
            video=True,
        )
        post["links"] = [{"title": "منبع خبر", "url": "https://example.com/source"}]
        html = render_page(post, [post], CHANNEL, "https://example.com/site")
        self.assertIn('rel="canonical" href="https://example.com/site/news/7166/"', html)
        self.assertIn('property="og:type" content="article"', html)
        self.assertIn('"@type":"NewsArticle"', html)
        self.assertIn("video-telegram-button", html)
        self.assertIn("تماشای ویدیو در تلگرام", html)
        self.assertNotIn("<video controls", html)
        self.assertIn('href="https://example.com/source"', html)
        self.assertIn('data-post-id="7166"', html)

    def test_article_without_public_video_links_to_telegram(self) -> None:
        post = make_post(
            7154,
            "تریلر جدید فصل دوم انیمه نمونه منتشر شد!",
            "تریلر جدید فصل دوم انیمه نمونه منتشر شد!\n📆 زمان پخش: ۲۰۲۷",
            media=True,
            video=False,
        )
        post["has_video"] = True
        post["video"] = {"source": "", "url": "", "duration": "0:52"}
        html = render_page(post, [post], CHANNEL, "https://example.com/site")
        self.assertIn("نسخهٔ کامل تریلر در وب عمومی تلگرام قابل دریافت نیست", html)
        self.assertIn("تماشا در تلگرام", html)
        self.assertNotIn("<video controls", html)


if __name__ == "__main__":
    unittest.main()
