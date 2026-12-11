<div dir="rtl">

# انیمه نیوز فارسی — نسخهٔ وب

سایت استاتیک و فارسی برای انتشار خودکار خبرهای کانال [PersianAnimeNews](https://t.me/PersianAnimeNews). هر ۳۰ دقیقه GitHub Actions پست‌های عمومی کانال را می‌خواند، تصاویر را ذخیره می‌کند، آرشیو JSON و RSS را می‌سازد و سایت را روی GitHub Pages منتشر می‌کند.

**بدون سرور، بدون توکن ربات، بدون هزینهٔ میزبانی و بدون وابستگی به سرویس واسط.**

## امکانات سایت

- نمایش آخرین پست‌های واقعی کانال، متن کامل، تصاویر و آلبوم‌ها
- لینک پست اصلی و پخش ویدیو در تلگرام
- جست‌وجوی فارسی و انگلیسی در عنوان، متن و هشتگ‌ها
- دسته‌بندی انیمه، مانگا، تریلر، صداپیشگان و تولدها
- مرتب‌سازی بر اساس تاریخ، بازدید و واکنش‌ها
- فهرست پربازدیدترین خبرها و موضوع‌های پرتکرار
- نشان‌کردن خبرها در مرورگر با Local Storage
- اشتراک‌گذاری، کپی لینک و لینک مستقیم به هر خبر (`#post-ID`)
- حالت روشن/تاریک، طراحی موبایل و رابط کاملاً RTL
- فونت Vazirmatn به‌صورت محلی، خوراک RSS و صفحهٔ 404
- ذخیرهٔ محلی تصاویر در هر به‌روزرسانی؛ در صورت خطای دانلود، لینک اصلی تصویر حفظ می‌شود
- بازیابی امن: اگر تلگرام موقتاً در دسترس نباشد، آرشیو قبلی از بین نمی‌رود

## راه‌اندازی GitHub Pages

1. در مخزن به **Settings → Pages** بروید.
2. در بخش **Build and deployment** گزینهٔ **Source** را روی **GitHub Actions** قرار دهید.
3. از تب **Actions** گردش‌کار **Update Telegram news and publish site** را انتخاب و **Run workflow** بزنید.
4. پس از پایان، سایت در نشانی زیر در دسترس است:

   <https://thegreatazizi.github.io/Persian-Anime-News/>

> برای اینکه Action بتواند آرشیو و تصاویر تازه را در مخزن ذخیره کند، در **Settings → Actions → General → Workflow permissions** گزینهٔ **Read and write permissions** را فعال کنید. اگر شاخه Protected باشد و Commit مجاز نباشد، انتشار همان اجرا همچنان انجام می‌شود؛ فقط آرشیو برای اجرای بعدی در مخزن باقی نمی‌ماند.

اجرای زمان‌بندی‌شده هر ۳۰ دقیقه است. GitHub ممکن است زمان اجرای Workflow را چند دقیقه عقب بیندازد. برای انتشار فوری، Workflow را به‌صورت دستی اجرا کنید.

## اجرای محلی

پایتون ۳٫۱۰ یا جدیدتر لازم است. برای سایت هیچ وابستگی Node یا فرایند Build سنگینی وجود ندارد.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python scripts/fetch_telegram.py --pages 3
python scripts/build_site.py
python -m http.server 8000 --directory _site
```

سپس `http://localhost:8000` را باز کنید. فایل `index.html` را مستقیماً با `file://` باز نکنید، چون مرورگر اجازهٔ خواندن JSON را نمی‌دهد.

برای اجرای تست‌ها:

```bash
python -m unittest discover -s tests -v
```

## آرشیو بیشتر

به‌صورت پیش‌فرض ۳ صفحهٔ تلگرام خوانده و حداکثر ۱۲۰ پست در آرشیو نگه داشته می‌شود. برای دریافت آرشیو بیشتر:

```bash
python scripts/fetch_telegram.py --pages 20 --max-posts 400
python scripts/build_site.py
```

تصاویر آرشیو هم داخل مخزن ذخیره می‌شوند؛ بنابراین هنگام افزایش تعداد پست‌ها، حجم مخزن و محدودیت ۱ گیگابایتی GitHub Pages را در نظر بگیرید. پست‌های قدیمی‌تر از سقف آرشیو و تصاویر بدون ارجاع به‌صورت خودکار حذف می‌شوند.

## به‌روزرسانی خودکار چگونه کار می‌کند؟

```text
Telegram public preview (t.me/s/PersianAnimeNews)
                    ↓
        scripts/fetch_telegram.py
                    ↓
      data/posts.json + media/ + feed.xml
                    ↓
          scripts/build_site.py
                    ↓
                  _site/
                    ↓
       actions/deploy-pages → GitHub Pages
```

- Scraper فقط نسخهٔ عمومی وب کانال را می‌خواند و هیچ Token یا دسترسی ادمین لازم ندارد.
- اجرای Action نتیجه را با آرشیو قبلی ادغام می‌کند و تغییرات را با حساب `github-actions[bot]` ثبت می‌کند.
- Commitهای خودکار دارای `[skip ci]` هستند و چرخهٔ اجرای مجدد ایجاد نمی‌کنند.
- خروجی Pages فقط فایل‌های عمومی سایت است؛ اسکریپر و تست‌ها منتشر نمی‌شوند.
- متن پست‌ها به‌صورت Plain Text ذخیره و با `textContent` در مرورگر نمایش داده می‌شود؛ HTML تلگرام اجرا نمی‌شود.

## ساختار پروژه

```text
.
├── .github/workflows/update-news.yml  # دریافت، تست، ذخیره و انتشار
├── assets/
│   ├── app.js                         # جست‌وجو، فیلتر، نشان‌ها و جزئیات خبر
│   ├── styles.css                     # ظاهر RTL، موبایل و حالت تاریک
│   └── fonts/                         # فونت آزاد Vazirmatn + مجوز OFL
├── data/posts.json                    # آرشیو تولیدشده از کانال
├── media/                             # تصاویر دانلودشدهٔ پست‌ها
├── scripts/fetch_telegram.py          # Parser و دانلودکنندهٔ تصاویر
├── scripts/build_site.py              # ساخت Artifact استاتیک
├── tests/test_fetch_telegram.py       # تست Parser بدون نیاز به شبکه
├── index.html
├── feed.xml                           # خوراک RSS تولیدشده
└── manifest.webmanifest
```

## تنظیمات و نگهداری

- زمان اجرا در فایل `.github/workflows/update-news.yml` و مقدار `cron` قابل تغییر است.
- شناسهٔ کانال در همان Workflow و در متغیر محیطی `TELEGRAM_CHANNEL` قرار دارد.
- حداکثر حجم هر تصویر ۱۵ مگابایت است؛ ویدیوها برای جلوگیری از حجم زیاد دانلود نمی‌شوند و لینک «تماشا در تلگرام» نمایش داده می‌شود.
- اگر تلگرام ساختار HTML نسخهٔ عمومی را تغییر دهد، تست‌ها و اجرای Action خطا را مشخص می‌کنند و آرشیو قبلی حذف نمی‌شود.
- هویت بصری سایت در `assets/styles.css` و نام/لینک‌ها در `index.html` قابل ویرایش است.

## حقوق محتوا

متن و تصاویر خبری متعلق به صاحبان اصلی آن‌ها هستند. این پروژه صرفاً محتوای کانال عمومی مالک مخزن را در قالب وب نمایش می‌دهد و به منابع بیرونی لینک می‌دهد. فونت Vazirmatn تحت مجوز SIL OFL در `assets/fonts/OFL.txt` همراه پروژه است.

</div>
