/**
 * 百度贴吧适配器
 *
 * DOM 结构（2026年6月版）：
 *   - 帖子页 URL: tieba.baidu.com/p/XXXXXXXXX
 *   - 主楼: div.pb-title-wrap（标题）+ div.pb-content-wrap（正文）
 *   - 评论区: div.pb-comment-list 虚拟滚动
 *   - 每条评论: div.pb-comment-item > .comment-content > .pb-rich-text > .pb-content-item > .pb-text-wrapper.text > span
 *   - 楼中楼: div.lzl-wrapper > div.pb-lzl-item（同样结构）
 *   - 广告: div.ylh-ad-container
 */
class TiebaAdapter extends PlatformAdapter {
  constructor() {
    super();
    this._seenTexts = new Set();
    this._lastScanTime = 0;
    this._cooldownMs = 3000;
  }

  name() {
    return "贴吧";
  }

  _isPostPage() {
    return /^\/p\/\d+/.test(window.location.pathname);
  }

  // ============================================================
  // 已知垃圾文本
  // ============================================================

  _isGarbageText(t) {
    const trimmed = t.trim();
    // 纯"回复"按钮文本
    if (/^回复$/.test(trimmed)) return true;

    const garbage = [
      "发贴千百度 文明第一步",
      "贴吧客户端",
      "广告",
      "加载中",
      "没有更多了",
    ];
    return garbage.some((g) => t.includes(g));
  }

  // ============================================================
  // 评论提取（主入口）
  // ============================================================

  extractComments() {
    const items = new Set();

    if (!this._isPostPage()) {
      console.log("[贴吧] extractComments: 非帖子页，跳过");
      return [];
    }

    // ---- 策略1: 主楼内容（标题 + 正文） ----
    const titleEl = document.querySelector(".pb-title-wrap .pb-title, .pb-title");
    if (titleEl) {
      const t = titleEl.textContent.trim();
      if (t.length >= 3 && /[一-鿿]/.test(t) && !this._isGarbageText(t)) {
        items.add(titleEl);
      }
    }

    const postContent = document.querySelector(".pb-content-wrap");
    if (postContent) {
      const textEl = postContent.querySelector(
        ".pb-text-wrapper.text span, .pb-text-wrapper"
      );
      if (textEl) {
        const t = textEl.textContent.trim();
        if (t.length >= 5 && /[一-鿿]{2,}/.test(t) && !this._isGarbageText(t)) {
          items.add(postContent);
        }
      }
    }

    // ---- 策略2: 评论（已渲染的虚拟滚动项） ----
    for (const el of document.querySelectorAll(".pb-comment-item")) {
      // 跳过广告
      if (el.closest(".ylh-ad-container")) continue;

      const textEl = el.querySelector(
        ".pb-text-wrapper.text span, .pb-text-wrapper"
      );
      if (textEl) {
        const t = textEl.textContent.trim();
        if (
          t.length >= 2 &&
          /[一-鿿]/.test(t) &&
          t.length < 3000 &&
          !this._isGarbageText(t)
        ) {
          if (!this._isSiderOrNav(el)) items.add(el);
        }
      }
    }

    // ---- 策略3: 楼中楼（子回复） ----
    for (const el of document.querySelectorAll(".pb-lzl-item")) {
      // 跳过广告
      if (el.closest(".ylh-ad-container")) continue;

      const textEl = el.querySelector(
        ".pb-text-wrapper.text span, .pb-text-wrapper"
      );
      if (textEl) {
        const t = textEl.textContent.trim();
        if (
          t.length >= 2 &&
          /[一-鿿]/.test(t) &&
          t.length < 3000 &&
          !this._isGarbageText(t)
        ) {
          if (!this._isSiderOrNav(el)) items.add(el);
        }
      }
    }

    // ---- 策略4: 兜底（虚拟滚动未渲染项不可达，此处只是以防万一） ----
    if (items.size === 0) {
      for (const el of document.querySelectorAll(
        ".pb-content-item .pb-text-wrapper span"
      )) {
        const t = el.textContent.trim();
        if (
          t.length >= 15 &&
          /[一-鿿]{4,}/.test(t) &&
          t.length < 3000 &&
          !this._isGarbageText(t)
        ) {
          if (!this._isSiderOrNav(el) && !el.closest(".ylh-ad-container")) {
            items.add(el.closest(".pb-comment-item, .pb-lzl-item") || el);
          }
        }
      }
    }

    const result = [...items].filter((el) => !this._shouldSkipElement(el));

    // 记录已见文本（供 shouldRescan 去重）
    this._lastScanTime = Date.now();
    for (const el of result) {
      const key = this.getText(el).substring(0, 80);
      if (key) this._seenTexts.add(key);
    }

    if (result.length > 0) {
      console.log(`[贴吧] extractComments: 找到 ${result.length} 条`);
    } else {
      console.log("[贴吧] extractComments: 未找到评论（可能还没有加载）");
    }
    return result;
  }

  // ============================================================
  // 文本提取
  // ============================================================

  getText(el) {
    // 对于 pb-comment-item / pb-lzl-item，从内部找文本
    const textEl = el.querySelector(
      ".pb-text-wrapper.text span, .pb-text-wrapper"
    );
    if (textEl) {
      const t = textEl.textContent.trim();
      return t.length > 500 ? t.substring(0, 500) : t;
    }
    const t = el.textContent.trim();
    return t.length > 500 ? t.substring(0, 500) : t;
  }

  // ============================================================
  // 强力扫描
  // ============================================================

  forceScan() {
    return this.extractComments();
  }

  reset() {
    this._seenTexts.clear();
    this._lastScanTime = 0;
  }

  // ============================================================
  // 点击检测（"回复"按钮或"展开 N 条回复"）
  // ============================================================

  isCommentClick(e) {
    if (!(e.target instanceof HTMLElement)) return false;
    return (
      e.target.closest(".reply") ||
      e.target.closest(".show-more-lzl") ||
      e.target.closest('[class*="reply"]') ||
      (e.target.textContent &&
        /回复/.test(e.target.textContent) &&
        e.target.closest('[class*="opera"]'))
    );
  }

  getClickRescanDelays() {
    return [800, 2500];
  }

  // ============================================================
  // Observer 配置 & Rescan
  // ============================================================

  observerConfig() {
    return { childList: true, subtree: true };
  }

  shouldRescan() {
    const now = Date.now();
    if (now - this._lastScanTime < this._cooldownMs) return false;

    // 检查是否有新渲染的评论（虚拟滚动加载更多）
    for (const el of document.querySelectorAll(
      ".pb-comment-item, .pb-lzl-item"
    )) {
      if (this._isSiderOrNav(el)) continue;
      if (el.closest(".ylh-ad-container")) continue;

      const t = this.getText(el);
      if (!t || t.length < 3 || !/[一-鿿]/.test(t)) continue;
      if (this._isGarbageText(t)) continue;

      const key = t.substring(0, 80);
      if (!this._seenTexts.has(key)) return true;
    }
    return false;
  }

  // ============================================================
  // 过滤
  // ============================================================

  _isSiderOrNav(el) {
    return !!el.closest(
      '[class*="_side_"], [class*="sidebar"], [class*="nav_"], ' +
        '[class*="Nav"], aside, nav'
    );
  }

  _shouldSkipElement(el) {
    if (el.nodeType !== 1) return true;
    const txt = el.textContent || "";
    if (this._isSiderOrNav(el)) return true;
    if (this._isGarbageText(txt)) return true;
    if (el.closest(".ylh-ad-container")) return true;

    // 纯表情/数字评论
    if (txt.length < 50 && !/[一-鿿]{4,}/.test(txt)) return true;

    // 只含操作按钮的栏
    const actions = ["回复", "赞", "分享"];
    if (txt.length < 100 && actions.filter((a) => txt.includes(a)).length >= 2)
      return true;

    return false;
  }

  // ============================================================
  // Debug
  // ============================================================

  dumpComments(elements) {
    console.log("🟢 ========== 贴吧 DOM Debug ==========");
    console.log(`URL: ${window.location.href}`);

    const items = document.querySelectorAll(".pb-comment-item");
    console.log(`\n.pb-comment-item 总数: ${items.length}`);
    items.forEach((el, i) => {
      const txt = this.getText(el).slice(0, 80);
      const garbage = this._isGarbageText(txt) ? " 🗑️" : "";
      console.log(`  [${i}]${garbage} "${txt}"`);
    });

    console.log("🟢 ====================================");
  }
}

// ============================================================
// 平台注册
// ============================================================

const PLATFORM_REGISTRY = [
  { host: "tieba.baidu.com", adapter: TiebaAdapter },
];
