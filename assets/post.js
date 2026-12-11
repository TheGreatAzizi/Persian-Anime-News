"use strict";

const articleState = {
  bookmarks: loadBookmarks(),
  toastTimer: 0,
};

const articleElements = {
  bookmark: document.querySelector("#bookmark-button"),
  theme: document.querySelector("#theme-button"),
  toast: document.querySelector("#toast"),
  progress: document.querySelector("#reading-progress"),
  share: document.querySelector("#share-button"),
  copy: document.querySelector("#copy-button"),
};

function loadBookmarks() {
  try {
    const saved = JSON.parse(localStorage.getItem("anime-news-bookmarks") || "[]");
    return new Set(Array.isArray(saved) ? saved.map(Number).filter(Number.isFinite) : []);
  } catch (_) {
    return new Set();
  }
}

function saveBookmarks() {
  try {
    localStorage.setItem("anime-news-bookmarks", JSON.stringify([...articleState.bookmarks]));
  } catch (_) {
    articleShowToast("ذخیرهٔ نشان‌ها در این مرورگر در دسترس نیست");
  }
}

function articleShowToast(message) {
  if (!articleElements.toast) return;
  clearTimeout(articleState.toastTimer);
  articleElements.toast.textContent = message;
  articleElements.toast.classList.add("is-visible");
  articleState.toastTimer = setTimeout(() => articleElements.toast.classList.remove("is-visible"), 3200);
}

const postId = Number(articleElements.bookmark?.dataset.postId);
const canBookmark = Number.isFinite(postId);

function renderBookmark() {
  if (!canBookmark || !articleElements.bookmark) return;
  const saved = articleState.bookmarks.has(postId);
  articleElements.bookmark.classList.toggle("is-saved", saved);
  articleElements.bookmark.setAttribute("aria-pressed", String(saved));
  articleElements.bookmark.setAttribute("aria-label", saved ? "حذف نشان خبر" : "نشان‌کردن خبر");
}

function toggleBookmark() {
  if (!canBookmark) return;
  if (articleState.bookmarks.has(postId)) {
    articleState.bookmarks.delete(postId);
    articleShowToast("خبر از نشان‌شده‌ها حذف شد");
  } else {
    articleState.bookmarks.add(postId);
    articleShowToast("خبر برای مطالعهٔ بعدی نشان شد");
  }
  saveBookmarks();
  renderBookmark();
}

async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const input = document.createElement("textarea");
      input.value = text;
      input.style.position = "fixed";
      input.style.opacity = "0";
      document.body.append(input);
      input.select();
      const copied = document.execCommand("copy");
      input.remove();
      if (!copied) throw new Error("Copy failed");
    }
    articleShowToast("لینک خبر کپی شد");
  } catch (_) {
    articleShowToast("کپی خودکار ممکن نبود؛ نشانی صفحه را از مرورگر کپی کنید");
  }
}

async function shareArticle() {
  const shareData = {
    title: document.title,
    text: document.querySelector(".article-lead")?.textContent || document.title,
    url: location.href,
  };
  if (!navigator.share) {
    copyText(location.href);
    return;
  }
  try {
    await navigator.share(shareData);
  } catch (error) {
    if (error.name !== "AbortError") copyText(location.href);
  }
}

function renderDates() {
  const formatter = new Intl.DateTimeFormat("fa-IR", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Asia/Tehran",
  });
  document.querySelectorAll("time[data-date]").forEach((time) => {
    const date = new Date(time.dataset.date);
    if (!Number.isNaN(date.getTime())) time.textContent = formatter.format(date);
  });
}

function renderReadingProgress() {
  if (!articleElements.progress) return;
  const scrollable = document.documentElement.scrollHeight - window.innerHeight;
  const percentage = scrollable > 0 ? Math.min(100, (window.scrollY / scrollable) * 100) : 0;
  articleElements.progress.style.width = `${percentage}%`;
}

function toggleTheme() {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  const themeColor = document.querySelector('meta[name="theme-color"]');
  if (themeColor) themeColor.content = next === "dark" ? "#0e1627" : "#f6f7fc";
  try { localStorage.setItem("anime-news-theme", next); } catch (_) { /* optional preference */ }
}

function initArticle() {
  renderBookmark();
  renderDates();
  renderReadingProgress();

  if (articleElements.bookmark) articleElements.bookmark.addEventListener("click", toggleBookmark);
  if (articleElements.theme) articleElements.theme.addEventListener("click", toggleTheme);
  if (articleElements.share) articleElements.share.addEventListener("click", shareArticle);
  if (articleElements.copy) articleElements.copy.addEventListener("click", () => copyText(location.href));

  window.addEventListener("scroll", renderReadingProgress, { passive: true });
  window.addEventListener("resize", renderReadingProgress);
  window.addEventListener("storage", (event) => {
    if (event.key !== "anime-news-bookmarks") return;
    articleState.bookmarks = loadBookmarks();
    renderBookmark();
  });

  const year = document.querySelector("#current-year");
  if (year) year.textContent = new Intl.NumberFormat("fa-IR", { useGrouping: false }).format(new Date().getFullYear());
}

initArticle();
