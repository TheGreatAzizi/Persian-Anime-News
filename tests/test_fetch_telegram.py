from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from fetch_telegram import (  # noqa: E402
    infer_category,
    make_title,
    parse_channel_page,
    parse_count,
    safe_image_url,
)


SAMPLE_HTML = """
<html><body>
<div class="tgme_channel_info_header_title">انیمه نیوز فارسی | اخبار انیمه و مانگا</div>
<div class="tgme_channel_info_description">تازه‌ترین اخبار انیمه<br/>به زبان فارسی</div>
<div class="tgme_channel_info_header"><i class="tgme_page_photo_image"><img src="https://cdn4.telesco.pe/file/avatar.jpg" /></i></div>
<div class="tgme_channel_info_counter"><span class="counter_value">8.19K</span> <span class="counter_type">subscribers</span></div>
<a class="tme_messages_more" data-before="120"></a>
<div class="js-widget_message" data-post="PersianAnimeNews/120">
  <div class="tgme_widget_message_bubble">
    <a class="tgme_widget_message_photo_wrap" style="width:800px;background-image:url('https://cdn4.telesco.pe/file/news.jpg')"></a>
    <div class="tgme_widget_message_video_player">
      <i class="tgme_widget_message_video_thumb js-message_video_thumb" style="background-image:url('https://cdn4.telesco.pe/file/trailer-thumb.jpg')"></i>
      <video src="https://cdn4.telesco.pe/file/trailer.mp4"></video>
      <span class="js-message_video_duration">1:30</span>
    </div>
    <div class="tgme_widget_message_text" dir="auto">
      <i class="emoji"><b>🛑</b></i> تریلر فصل دوم انیمه <b>نمونه</b> منتشر شد!<br/>
      📆 زمان پخش: زمستان<br/><blockquote>داستان تازه‌ای آغاز می‌شود.</blockquote><br/>
      ℹ️ <a href="https://example.com/source">منبع خبر</a><br/>
      #️⃣ <a href="?q=%23anime">#anime</a> <a href="?q=%23trailer">#trailer</a><br/>
      📰 <a href="https://t.me/PersianAnimeNews">@PersianAnimeNews</a>
    </div>
    <span class="tgme_widget_message_views">1.25K</span>
    <div class="tgme_widget_message_reactions"><span class="tgme_reaction">🔥 12</span><span class="tgme_reaction">❤️ 3</span></div>
    <a class="tgme_widget_message_date"><time datetime="2026-12-10T18:30:00+00:00">18:30</time></a>
  </div>
</div>
<div class="js-widget_message" data-post="PersianAnimeNews/119">
  <div class="tgme_widget_message_bubble">
    <div class="tgme_widget_message_text">امروز تولد ویس اکتور محبوبمان است<br/>#️⃣ #Birthday #VoiceActor</div>
    <span class="tgme_widget_message_views">350</span>
    <a class="tgme_widget_message_date"><time datetime="2026-12-09T10:00:00+00:00">10:00</time></a>
  </div>
</div>
</body></html>
"""


class TelegramParserTests(unittest.TestCase):
    def test_parses_channel_and_posts(self) -> None:
        channel, posts, before = parse_channel_page(SAMPLE_HTML, "PersianAnimeNews")
        self.assertEqual(channel["subscribers"], "8.19K")
        self.assertIn("تازه‌ترین اخبار انیمه", channel["description"])
        self.assertEqual(before, 120)
        self.assertEqual(len(posts), 2)

        post = posts[0]
        self.assertEqual(post["id"], 120)
        self.assertEqual(post["title"], "تریلر فصل دوم انیمه نمونه منتشر شد!")
        self.assertEqual(post["views"], 1250)
        self.assertEqual(post["reactions"], 15)
        self.assertEqual(post["category"], "trailer")
        self.assertEqual(post["tags"], ["anime", "trailer"])
        self.assertEqual(post["links"], [{"title": "منبع خبر", "url": "https://example.com/source"}])
        self.assertEqual(post["media"][0], {
            "source": "https://cdn4.telesco.pe/file/trailer-thumb.jpg",
            "url": "https://cdn4.telesco.pe/file/trailer-thumb.jpg",
            "kind": "video",
        })
        self.assertEqual(post["media"][1]["source"], "https://cdn4.telesco.pe/file/news.jpg")
        self.assertTrue(post["has_video"])
        self.assertEqual(post["video"]["source"], "https://cdn4.telesco.pe/file/trailer.mp4")
        self.assertEqual(post["video"]["duration"], "1:30")
        self.assertNotIn("@PersianAnimeNews", post["text"])
        self.assertNotIn("#anime", post["text"])
        self.assertEqual(post["links"][0]["url"], "https://example.com/source")

    def test_categories_and_plain_text_tags(self) -> None:
        _, posts, _ = parse_channel_page(SAMPLE_HTML, "PersianAnimeNews")
        self.assertEqual(posts[1]["category"], "voice")
        self.assertEqual(posts[1]["tags"], ["Birthday", "VoiceActor"])
        self.assertEqual(infer_category("مانگا جدید معرفی شد", [])[0], "manga")
        self.assertEqual(infer_category("تریلر انیمه جدید\nℹ️ Manga Mogura Re", [])[0], "trailer")
        self.assertEqual(infer_category("خبر مهم انیمه\nℹ️ Manga Mogura Re", [])[0], "anime")

    def test_compact_counts(self) -> None:
        self.assertEqual(parse_count("1.12K"), 1120)
        self.assertEqual(parse_count("2M"), 2_000_000)
        self.assertEqual(parse_count("358"), 358)
        self.assertEqual(parse_count("not available"), 0)

    def test_long_titles_are_truncated_at_a_word(self) -> None:
        title = make_title("🛑 " + "خبر " * 80, 1)
        self.assertLessEqual(len(title), 115)
        self.assertTrue(title.endswith("…"))

    def test_only_expected_image_hosts_are_downloaded(self) -> None:
        self.assertTrue(safe_image_url("https://cdn4.telesco.pe/file/a.jpg"))
        self.assertFalse(safe_image_url("https://telesco.pe.example.com/a.jpg"))
        self.assertFalse(safe_image_url("http://cdn4.telesco.pe/file/a.jpg"))


if __name__ == "__main__":
    unittest.main()
