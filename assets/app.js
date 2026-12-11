"use strict";

const CHANNEL_URL = "https://t.me/PersianAnimeNews";
const PAGE_SIZE = 7;
const numberFormatter = new Intl.NumberFormat("fa-IR");
const dateFormatter = new Intl.DateTimeFormat("fa-IR", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "Asia/Tehran",
});
const dateTimeFormatter = new Intl.DateTimeFormat("fa-IR", {
  day: "numeric",
  month: "long",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Asia/Tehran",
});

const state = {
  posts: [],
  channel: {},
  generatedAt: "",
  category: "all",
  query: "",
  sort: "latest",
  savedOnly: false,
  visible: PAGE_SIZE,
  currentPost: null,
  bookmarks: loadBookmarks(),
};

const elements = {
  grid: document.querySelector("#news-grid"),
  resultCount: document.querySelector("#result-count"),
  search: document.querySelector("#search-input"),
  sort: document.querySelector("#sort-select"),
  newsHeading: document.querySelector("#news-heading"),
  error: document.querySelector("#error-state"),
  empty: document.querySelector("#empty-state"),
  loadMoreWrap: document.querySelector("#load-more-wrap"),
  loadMore: document.querySelector("#load-more"),
  loadProgress: document.querySelector("#load-progress"),
  activeFilter: document.querySelector("#active-filter"),
  activeFilterText: document.querySelector("#active-filter-text"),
  savedButton: document.querySelector("#saved-button"),
  savedCount: document.querySelector("#saved-count"),
  dialog: document.querySelector("#post-dialog"),
  dialogContent: document.querySelector("#dialog-content"),
  toast: document.querySelector("#toast"),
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
    localStorage.setItem("anime-news-bookmarks", JSON.stringify([...state.bookmarks]));
  } catch (_) {
    showToast("ذخیرهٔ نشان‌ها در این مرورگر در دسترس نیست");
  }
}

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined && text !== null) element.textContent = String(text);
  return element;
}

function icon(name, className = "") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("aria-hidden", "true");
  if (className) svg.setAttribute("class", className);
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#icon-${name}`);
  svg.append(use);
  return svg;
}

function withIcon(tag, className, label, iconName) {
  const element = node(tag, className, label);
  element.append(icon(iconName));
  return element;
}

function safeUrl(value) {
  try {
    const url = new URL(value, document.baseURI);
    return ["http:", "https:"].includes(url.protocol) ? url.href : "";
  } catch (_) {
    return "";
  }
}

function validDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function formatDate(value, includeTime = false) {
  const date = validDate(value);
  if (!date) return "زمان نامشخص";
  return (includeTime ? dateTimeFormatter : dateFormatter).format(date);
}

function formatNumber(value) {
  return numberFormatter.format(Number.isFinite(Number(value)) ? Number(value) : 0);
}

function formatSubscribers(value) {
  const match = String(value || "").match(/([\d.]+)\s*([KM])?/i);
  if (!match) return value || "—";
  const number = Number(match[1]);
  if (!Number.isFinite(number)) return "—";
  const suffix = match[2]?.toUpperCase();
  const formatted = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 2 }).format(number);
  return formatted + (suffix === "K" ? " هزار" : suffix === "M" ? " میلیون" : "");
}

function normalizeText(value) {
  return String(value || "")
    .toLocaleLowerCase("fa")
    .replace(/[يى]/g, "ی")
    .replace(/ك/g, "ک")
    .replace(/[ؤ]/g, "و")
    .replace(/[إأٱ]/g, "ا")
    .replace(/[\u064B-\u065F\u0670]/g, "")
    .replace(/[\u200c\u200f\u200e]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function postMedia(post) {
  return Array.isArray(post?.media) ? post.media.filter((item) => safeUrl(item?.url)) : [];
}

function makeImage(item, alt, options = {}) {
  const image = node("img", options.className || "");
  image.src = safeUrl(item?.url || item);
  image.alt = alt || "";
  image.loading = options.eager ? "eager" : "lazy";
  image.decoding = "async";
  if (options.eager) image.fetchPriority = "high";
  if (options.referrerPolicy) image.referrerPolicy = "no-referrer";
  return image;
}

function mediaButton(post, eager = false) {
  const wrapper = node("div", `card-media${post.has_video ? " video" : ""}`);
  const opener = node("button", "media-open");
  opener.type = "button";
  opener.setAttribute("aria-label", `مشاهدهٔ خبر: ${post.title}`);
  opener.addEventListener("click", () => openPost(post.id));

  const media = postMedia(post);
  if (media.length) {
    const image = makeImage(media[0], `تصویر خبر: ${post.title}`, { eager, referrerPolicy: true });
    image.addEventListener("error", () => {
      image.remove();
      wrapper.classList.add("no-preview");
    }, { once: true });
    opener.append(image);
  } else {
    wrapper.classList.add("no-preview");
  }
  wrapper.append(opener);
  wrapper.append(node("span", "media-category", post.category_label || "خبر"));

  if (post.has_video) {
    const play = node("span", "media-play", "ویدیو");
    play.prepend(icon("play"));
    wrapper.append(play);
  }

  const bookmark = node("button", `bookmark-toggle${state.bookmarks.has(post.id) ? " is-saved" : ""}`);
  bookmark.type = "button";
  const saved = state.bookmarks.has(post.id);
  bookmark.setAttribute("aria-label", saved ? "حذف نشان خبر" : "نشان‌کردن خبر");
  bookmark.setAttribute("aria-pressed", String(saved));
  bookmark.append(icon("bookmark"));
  bookmark.addEventListener("click", () => toggleBookmark(post.id));
  wrapper.append(bookmark);
  return wrapper;
}

function createCard(post, featured = false, eager = false) {
  const card = node("article", `news-card${featured ? " is-featured" : ""}`);
  card.dataset.postId = post.id;
  card.append(mediaButton(post, eager));

  const body = node("div", "card-body");
  const heading = node("h3");
  const titleButton = node("button", "card-title-button", post.title);
  titleButton.type = "button";
  titleButton.dir = "auto";
  titleButton.addEventListener("click", () => openPost(post.id));
  heading.append(titleButton);
  body.append(heading);

  if (post.summary) body.append(node("p", "card-summary", post.summary));

  const visibleTags = (post.tags || []).filter((tag) => !["anime", "animenews", "انیمه"].includes(tag.toLocaleLowerCase())).slice(0, 3);
  if (visibleTags.length) {
    const tags = node("div", "card-tags");
    visibleTags.forEach((tag) => tags.append(node("button", "card-tag", `#${tag}`)));
    [...tags.children].forEach((button) => {
      button.type = "button";
      button.addEventListener("click", () => searchForTag(button.textContent));
    });
    body.append(tags);
  }

  const meta = node("div", "card-meta");
  const date = node("span", "", formatDate(post.published_at));
  date.prepend(icon("calendar"));
  const views = node("span", "", `${formatNumber(post.views)} بازدید`);
  views.prepend(icon("eye"));
  meta.append(date, views);
  if (post.reactions > 0) {
    const reactions = node("span", "", formatNumber(post.reactions));
    reactions.prepend(icon("heart"));
    meta.append(reactions);
  }
  const open = withIcon("button", "card-open", "ادامه", "arrow-left");
  open.type = "button";
  open.setAttribute("aria-label", `ادامه — متن کامل خبر ${post.title}`);
  open.addEventListener("click", () => openPost(post.id));
  meta.append(open);
  body.append(meta);
  card.append(body);
  return card;
}

function filteredPosts() {
  const query = normalizeText(state.query);
  const filtered = state.posts.filter((post) => {
    if (state.savedOnly && !state.bookmarks.has(post.id)) return false;
    if (state.category !== "all" && post.category !== state.category) return false;
    if (!query) return true;
    const searchable = normalizeText([
      post.title,
      post.text,
      post.summary,
      ...(post.tags || []).map((tag) => `#${tag}`),
    ].join(" "));
    return searchable.includes(query);
  });

  return filtered.sort((a, b) => {
    if (state.sort === "popular") return (b.views || 0) - (a.views || 0);
    if (state.sort === "reactions") return (b.reactions || 0) - (a.reactions || 0);
    return new Date(b.published_at) - new Date(a.published_at) || b.id - a.id;
  });
}

function renderGrid() {
  const posts = filteredPosts();
  const visible = posts.slice(0, state.visible);
  elements.grid.setAttribute("aria-busy", "false");
  elements.grid.replaceChildren(...visible.map((post, index) => createCard(post, index === 0, index === 0)));
  elements.grid.hidden = visible.length === 0;
  elements.resultCount.textContent = formatNumber(posts.length);
  elements.empty.hidden = visible.length !== 0;
  elements.error.hidden = true;

  if (!visible.length) {
    document.querySelector("#empty-title").textContent = state.savedOnly ? "هنوز خبری نشان نکرده‌اید" : "خبری با این مشخصات پیدا نشد";
    document.querySelector("#empty-description").textContent = state.savedOnly
      ? "روی نشانِ کنار هر خبر بزنید تا برای مطالعهٔ بعدی اینجا نگه داشته شود."
      : "عبارت دیگری را امتحان کنید یا فیلترهای جست‌وجو را حذف کنید.";
  }

  elements.loadMoreWrap.hidden = posts.length <= state.visible || posts.length === 0;
  if (!elements.loadMoreWrap.hidden) {
    elements.loadProgress.textContent = `نمایش ${formatNumber(visible.length)} از ${formatNumber(posts.length)} خبر`;
  }
  renderActiveFilter(posts.length);
}

function renderActiveFilter(count) {
  const filters = [];
  if (state.savedOnly) filters.push("نشان‌شده‌ها");
  if (state.category !== "all") {
    const active = document.querySelector(`[data-category="${state.category}"]`);
    if (active) filters.push(active.textContent);
  }
  if (state.query) filters.push(`جست‌وجو: ${state.query}`);
  elements.activeFilter.hidden = filters.length === 0;
  elements.activeFilterText.textContent = filters.length ? `${filters.join(" · ")} — ${formatNumber(count)} نتیجه` : "";
}

function renderHero() {
  const post = state.posts[0];
  if (!post) return;
  document.querySelector("#hero-news-title").textContent = post.title;
  document.querySelector("#hero-category").textContent = post.category_label;
  const visual = document.querySelector("#hero-visual");
  visual.onclick = () => openPost(post.id);
  const media = postMedia(post);
  if (media.length) {
    const image = document.querySelector("#hero-image");
    image.src = safeUrl(media[0].url);
    image.alt = `تصویر خبر: ${post.title}`;
    image.referrerPolicy = "no-referrer";
    image.hidden = false;
    image.onload = () => visual.classList.add("is-loaded");
    image.onerror = () => {
      visual.classList.remove("is-loaded");
      image.hidden = true;
    };
  }
}

function renderNewsline() {
  const container = document.querySelector("#newsline-items");
  const buttons = state.posts.slice(0, 3).map((post) => {
    const button = node("button", "", post.title);
    button.type = "button";
    button.addEventListener("click", () => openPost(post.id));
    return button;
  });
  container.replaceChildren(...buttons);
  document.querySelector("#last-update").textContent = state.generatedAt
    ? `به‌روزرسانی: ${formatDate(state.generatedAt, true)}`
    : "به‌روزرسانی خودکار";
}

function renderPopular() {
  const list = document.querySelector("#popular-list");
  const popular = [...state.posts].sort((a, b) => b.views - a.views).slice(0, 5);
  const items = popular.map((post, index) => {
    const item = node("li", "popular-item");
    const button = node("button", "popular-button");
    button.type = "button";
    button.addEventListener("click", () => openPost(post.id));
    button.append(node("span", "pop-rank", formatNumber(index + 1)));
    const media = postMedia(post);
    if (media.length) {
      const image = makeImage(media[0], "", { className: "pop-thumb", referrerPolicy: true });
      image.addEventListener("error", () => image.remove(), { once: true });
      button.append(image);
    }
    const copy = node("span", "pop-copy");
    copy.append(node("strong", "", post.title), node("small", "", `${formatNumber(post.views)} بازدید`));
    button.append(copy);
    item.append(button);
    return item;
  });
  list.replaceChildren(...items);
}

function renderTags() {
  const frequencies = new Map();
  state.posts.forEach((post) => (post.tags || []).forEach((tag) => {
    const normalized = tag.toLocaleLowerCase();
    if (["anime", "animenews", "انیمه", "news", "اخبار_انیمه"].includes(normalized)) return;
    const current = frequencies.get(tag) || 0;
    frequencies.set(tag, current + 1);
  }));
  const tags = [...frequencies.entries()].sort((a, b) => b[1] - a[1]).slice(0, 14);
  const container = document.querySelector("#tag-cloud");
  if (!tags.length) {
    container.replaceChildren(node("span", "sidebar-loading", "موضوعی ثبت نشده است"));
    return;
  }
  container.replaceChildren(...tags.map(([tag, count]) => {
    const button = node("button", "", `#${tag} · ${formatNumber(count)}`);
    button.type = "button";
    button.addEventListener("click", () => searchForTag(`#${tag}`));
    return button;
  }));
}

function applyChannelInfo() {
  const channel = state.channel || {};
  document.querySelector("#subscriber-count").textContent = formatSubscribers(channel.subscribers);
  if (channel.description) document.querySelector("#channel-description").textContent = channel.description;
  if (channel.name) {
    document.querySelectorAll(".channel-profile strong").forEach((item) => { item.textContent = channel.name; });
  }
  if (channel.avatar && safeUrl(channel.avatar)) {
    ["#header-avatar", "#about-avatar"].forEach((selector) => {
      const image = document.querySelector(selector);
      image.src = safeUrl(channel.avatar);
      image.referrerPolicy = "no-referrer";
      image.addEventListener("error", () => { image.src = "assets/favicon.svg"; }, { once: true });
    });
  }
}

function renderSaved() {
  const count = state.bookmarks.size;
  elements.savedCount.hidden = count === 0;
  elements.savedCount.textContent = formatNumber(count);
  elements.savedButton.setAttribute("aria-pressed", String(state.savedOnly));
  elements.savedButton.setAttribute("aria-label", state.savedOnly ? "نمایش همهٔ خبرها" : "نمایش خبرهای نشان‌شده");
  elements.newsHeading.textContent = state.savedOnly ? "خبرهای نشان‌شده" : "تازه‌ترین خبرها";
}

function renderAll() {
  renderSaved();
  renderGrid();
  renderPopular();
  renderTags();
}

function resetFilters() {
  state.category = "all";
  state.query = "";
  state.sort = "latest";
  state.savedOnly = false;
  state.visible = PAGE_SIZE;
  elements.search.value = "";
  elements.sort.value = "latest";
  document.querySelectorAll("[data-category]").forEach((button) => {
    const active = button.dataset.category === "all";
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  renderAll();
}

function searchForTag(tag) {
  state.query = tag;
  state.category = "all";
  state.savedOnly = false;
  state.visible = PAGE_SIZE;
  elements.search.value = tag;
  document.querySelectorAll("[data-category]").forEach((button) => {
    const active = button.dataset.category === "all";
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  if (elements.dialog.open) closeDialog();
  renderAll();
  document.querySelector("#news").scrollIntoView({ behavior: "smooth", block: "start" });
}

function toggleBookmark(id) {
  const wasSaved = state.bookmarks.has(id);
  if (wasSaved) state.bookmarks.delete(id);
  else state.bookmarks.add(id);
  saveBookmarks();
  showToast(wasSaved ? "خبر از نشان‌شده‌ها حذف شد" : "خبر برای مطالعهٔ بعدی نشان شد");
  if (state.currentPost?.id === id && elements.dialog.open) openPost(id, false);
  renderAll();
}

function setDialogMeta(post) {
  const meta = node("div", "dialog-meta");
  const date = node("span", "", formatDate(post.published_at, true));
  date.prepend(icon("calendar"));
  const views = node("span", "", `${formatNumber(post.views)} بازدید در تلگرام`);
  views.prepend(icon("eye"));
  meta.append(date, views);
  if (post.reactions > 0) {
    const reactions = node("span", "", `${formatNumber(post.reactions)} واکنش`);
    reactions.prepend(icon("heart"));
    meta.append(reactions);
  }
  return meta;
}

function openPost(id, updateHash = true) {
  const post = state.posts.find((item) => item.id === Number(id));
  if (!post) return;
  state.currentPost = post;
  const fragment = document.createDocumentFragment();
  const media = postMedia(post);

  if (media.length) {
    const hero = node("div", "dialog-hero");
    const image = makeImage(media[0], `تصویر خبر: ${post.title}`, { eager: true, referrerPolicy: true });
    image.addEventListener("error", () => hero.remove(), { once: true });
    hero.append(image);
    fragment.append(hero);
  }

  const body = node("article", "dialog-body");
  body.append(node("span", "dialog-category", post.category_label));
  const title = node("h2", "", post.title);
  title.id = "dialog-title";
  title.dir = "auto";
  body.append(title, setDialogMeta(post));

  const text = node("div", "dialog-text");
  const paragraphs = String(post.text || post.summary || "").split(/\n\s*\n/).filter((part) => part.trim());
  paragraphs.forEach((paragraph) => {
    const line = node("p", "", paragraph.trim());
    line.dir = "auto";
    text.append(line);
  });
  body.append(text);

  if (media.length > 1) {
    const gallery = node("div", "dialog-gallery");
    media.slice(1).forEach((item, index) => {
      const link = node("a", "dialog-gallery-item");
      link.href = safeUrl(item.url);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.setAttribute("aria-label", `نمایش اندازهٔ کامل تصویر ${index + 2}`);
      link.append(makeImage(item, `تصویر ${index + 2} خبر`, { referrerPolicy: true }));
      gallery.append(link);
    });
    body.append(gallery);
  }

  if (post.links?.length) {
    const sources = node("div", "dialog-links");
    sources.append(node("strong", "", "لینک‌های مربوط به خبر"));
    post.links.forEach((item) => {
      const href = safeUrl(item.url);
      if (!href) return;
      const link = withIcon("a", "", item.title || href, "external");
      link.href = href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.dir = "auto";
      sources.append(link);
    });
    body.append(sources);
  }

  if (post.tags?.length) {
    const tags = node("div", "dialog-tags");
    post.tags.forEach((tag) => {
      const button = node("button", "card-tag", `#${tag}`);
      button.type = "button";
      button.addEventListener("click", () => searchForTag(`#${tag}`));
      tags.append(button);
    });
    body.append(tags);
  }

  const actions = node("div", "dialog-actions");
  const original = withIcon("a", "is-primary", post.has_video ? "تماشا در تلگرام" : "پست اصلی در تلگرام", post.has_video ? "play" : "send");
  original.href = safeUrl(post.url) || CHANNEL_URL;
  original.target = "_blank";
  original.rel = "noopener noreferrer";
  const share = withIcon("button", "", "اشتراک‌گذاری", "share");
  share.type = "button";
  share.addEventListener("click", () => sharePost(post));
  const copy = withIcon("button", "", "کپی لینک", "copy");
  copy.type = "button";
  copy.addEventListener("click", () => copyPostLink(post));
  const save = withIcon("button", state.bookmarks.has(post.id) ? "is-saved" : "", state.bookmarks.has(post.id) ? "نشان شده" : "نشان‌کردن", "bookmark");
  save.type = "button";
  save.addEventListener("click", () => toggleBookmark(post.id));
  actions.append(original, share, copy, save);
  body.append(actions);
  fragment.append(body);

  elements.dialogContent.replaceChildren(fragment);
  if (!elements.dialog.open) elements.dialog.showModal();
  document.body.classList.add("dialog-open");
  if (updateHash) history.replaceState(null, "", `${location.pathname}${location.search}#post-${post.id}`);
}

function closeDialog() {
  if (elements.dialog.open) elements.dialog.close();
  document.body.classList.remove("dialog-open");
  state.currentPost = null;
  if (location.hash.startsWith("#post-")) history.replaceState(null, "", `${location.pathname}${location.search}`);
}

function postShareUrl(post) {
  return `${location.origin}${location.pathname}${location.search}#post-${post.id}`;
}

async function copyText(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const input = node("textarea");
      input.value = text;
      input.style.position = "fixed";
      input.style.opacity = "0";
      document.body.append(input);
      input.select();
      const copied = document.execCommand("copy");
      input.remove();
      if (!copied) throw new Error("Copy failed");
    }
    showToast("لینک خبر کپی شد");
  } catch (_) {
    showToast("کپی خودکار ممکن نبود؛ لینک پست تلگرام را باز کنید");
  }
}

function copyPostLink(post) {
  copyText(postShareUrl(post));
}

async function sharePost(post) {
  if (!navigator.share) {
    copyPostLink(post);
    return;
  }
  try {
    await navigator.share({ title: post.title, text: post.summary, url: postShareUrl(post) });
  } catch (error) {
    if (error.name !== "AbortError") copyPostLink(post);
  }
}

let toastTimer;
function showToast(message) {
  clearTimeout(toastTimer);
  elements.toast.textContent = message;
  elements.toast.classList.add("is-visible");
  toastTimer = setTimeout(() => elements.toast.classList.remove("is-visible"), 3200);
}

async function loadNews() {
  elements.error.hidden = true;
  elements.grid.hidden = false;
  elements.grid.setAttribute("aria-busy", "true");
  try {
    const response = await fetch("data/posts.json", { cache: "no-cache" });
    if (!response.ok) throw new Error(`News request failed: ${response.status}`);
    const data = await response.json();
    if (!data || !Array.isArray(data.posts) || !data.posts.length) throw new Error("News archive is empty");
    state.posts = data.posts.filter((post) => Number.isFinite(Number(post.id)) && post.title).map((post) => ({ ...post, id: Number(post.id) }));
    state.channel = data.channel || {};
    state.generatedAt = data.generated_at || "";
    applyChannelInfo();
    renderHero();
    renderNewsline();
    renderAll();
    openInitialHash();
  } catch (error) {
    console.error(error);
    elements.grid.hidden = true;
    elements.grid.setAttribute("aria-busy", "false");
    elements.empty.hidden = true;
    elements.loadMoreWrap.hidden = true;
    elements.error.hidden = false;
    elements.resultCount.textContent = "۰";
    document.querySelector("#popular-list").replaceChildren(node("li", "sidebar-loading", "خبری در دسترس نیست"));
  }
}

function openInitialHash() {
  const match = location.hash.match(/^#post-(\d+)$/);
  if (match) openPost(Number(match[1]), false);
}

function showPopular() {
  state.sort = "popular";
  state.savedOnly = false;
  state.visible = PAGE_SIZE;
  elements.sort.value = "popular";
  renderAll();
  document.querySelector("#news").scrollIntoView({ behavior: "smooth", block: "start" });
}

function bindEvents() {
  elements.search.addEventListener("input", () => {
    state.query = elements.search.value.trim();
    state.visible = PAGE_SIZE;
    renderGrid();
  });
  elements.sort.addEventListener("change", () => {
    state.sort = elements.sort.value;
    state.visible = PAGE_SIZE;
    renderGrid();
  });
  document.querySelectorAll("[data-category]").forEach((button) => {
    button.addEventListener("click", () => {
      state.category = button.dataset.category;
      state.visible = PAGE_SIZE;
      document.querySelectorAll("[data-category]").forEach((item) => {
        const active = item === button;
        item.classList.toggle("is-active", active);
        item.setAttribute("aria-pressed", String(active));
      });
      renderGrid();
    });
  });
  elements.loadMore.addEventListener("click", () => {
    state.visible += 6;
    renderGrid();
  });
  elements.savedButton.addEventListener("click", () => {
    state.savedOnly = !state.savedOnly;
    state.visible = PAGE_SIZE;
    renderAll();
    document.querySelector("#news").scrollIntoView({ behavior: "smooth", block: "start" });
  });
  document.querySelector("#clear-filters").addEventListener("click", resetFilters);
  document.querySelector("#empty-clear").addEventListener("click", resetFilters);
  document.querySelector("#retry-button").addEventListener("click", loadNews);
  document.querySelector("#popular-nav").addEventListener("click", showPopular);
  document.querySelector("#footer-popular").addEventListener("click", showPopular);
  document.querySelector("#dialog-close").addEventListener("click", closeDialog);
  elements.dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeDialog();
  });
  elements.dialog.addEventListener("click", (event) => {
    if (event.target === elements.dialog) closeDialog();
  });
  elements.dialog.addEventListener("close", () => document.body.classList.remove("dialog-open"));

  document.querySelector("#theme-button").addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    document.querySelector('meta[name="theme-color"]').content = next === "dark" ? "#0e1627" : "#f6f7fc";
    try { localStorage.setItem("anime-news-theme", next); } catch (_) { /* optional preference */ }
  });

  document.addEventListener("keydown", (event) => {
    const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName) || document.activeElement?.isContentEditable;
    if (event.key === "/" && !typing && !elements.dialog.open) {
      event.preventDefault();
      elements.search.focus();
    }
  });
  window.addEventListener("hashchange", () => {
    const match = location.hash.match(/^#post-(\d+)$/);
    if (match) openPost(Number(match[1]), false);
    else if (elements.dialog.open) closeDialog();
  });
  window.addEventListener("scroll", () => {
    document.querySelector(".site-header").classList.toggle("is-scrolled", window.scrollY > 12);
  }, { passive: true });
}

function init() {
  bindEvents();
  document.querySelector("#current-year").textContent = new Intl.NumberFormat("fa-IR", { useGrouping: false }).format(new Date().getFullYear());
  const theme = document.documentElement.dataset.theme || "light";
  document.querySelector('meta[name="theme-color"]').content = theme === "dark" ? "#0e1627" : "#f6f7fc";
  loadNews();
}

init();
