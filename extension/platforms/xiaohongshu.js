/**
 * 小红书适配器
 *
 * DOM 结构（2026年6月版）：
 *   - 探索页: section.note-item .title span（笔记标题）
 *   - 详情页: #noteContainer（笔记容器）
 *     - 正文: #detail-desc .desc .note-text
 *     - 评论区: .comments-container
 *       - 父评论: .comment-item（含 .content .note-text）
 *       - 子回复: .comment-item.comment-item-sub（同结构）
 *
 * 提取策略：
 *   1. 详情页（/explore/[note_id]）：从评论区提取 .comment-item
 *   2. 探索页：从 feed 取笔记标题（作为帖子内容）
 *   3. 兜底：通用 div
 */
class XiaohongshuAdapter extends PlatformAdapter {
  constructor() {
    super();
    this._seenTexts = new Set();
    this._lastScanTime = 0;
    this._cooldownMs = 3000;
    this._lastCommentCount = 0;
  }

  name() {
    return "小红书";
  }

  _isDetailPage() {
    return /^\/explore\/[a-f0-9]+/.test(window.location.pathname);
  }

  // ============================================================
  // 已知垃圾文本
  // ============================================================

  _isGarbageText(t) {
    const trimmed = t.trim();
    if (!trimmed || trimmed.length < 2) return true;

    const garbage = [
      "说点什么...",
      "说点什么",
      "加载中",
      "没有更多了",
      "登录探索更多内容",
      "登录后即可评论",
      "评论暂时被关闭",
      "发送",
      "取消",
      "关注",
      "登录",
    ];
    return garbage.some((g) => trimmed.includes(g));
  }

  // ============================================================
  // 评论提取（主入口）
  // ============================================================

  extractComments() {
    const items = new Set();

    if (this._isDetailPage()) {
      // ---- 策略1: 详情页评论区 ----
      this._extractDetailComments(items);

      // 如果评论区没找到，尝试从笔记正文提取
      if (items.size === 0) {
        this._extractNoteContent(items);
      }
    } else {
      // ---- 策略2: 探索页 feed ----
      this._extractFeedPosts(items);
    }

    // ---- 策略3: 兜底 ----
    if (items.size === 0) {
      this._extractFallback(items);
    }

    const result = [...items].filter((el) => !this._shouldSkipElement(el));

    // 记录已见文本（供 shouldRescan 去重）
    this._lastScanTime = Date.now();
    for (const el of result) {
      const key = this.getText(el).substring(0, 80);
      if (key) this._seenTexts.add(key);
    }

    if (result.length > 0) {
      console.log(`[小红书] extractComments: 找到 ${result.length} 条`);
    } else {
      console.log("[小红书] extractComments: 未找到内容（可能还没有加载）");
    }
    return result;
  }

  // ============================================================
  // 详情页评论区提取
  // ============================================================

  _extractDetailComments(items) {
    // 父评论 + 子回复统一通过 .comment-item 提取
    for (const el of document.querySelectorAll(".comment-item")) {
      const textEl = el.querySelector(".content .note-text");
      if (!textEl) continue;

      const t = textEl.textContent.trim();
      if (t.length >= 2 && /[一-鿿]/.test(t) && t.length < 3000 && !this._isGarbageText(t)) {
        // 用 .comment-item 自身作为容器（点击恢复时覆盖整个评论）
        items.add(el);
      }
    }
  }

  // ============================================================
  // 笔记正文提取
  // ============================================================

  _extractNoteContent(items) {
    const descEl = document.querySelector("#detail-desc .desc .note-text");
    if (descEl) {
      const t = descEl.textContent.trim();
      if (t.length >= 5 && /[一-鿿]{2,}/.test(t) && !this._isGarbageText(t)) {
        items.add(descEl);
      }
    }
  }

  // ============================================================
  // 探索页 Feed 提取
  // ============================================================

  _extractFeedPosts(items) {
    for (const section of document.querySelectorAll("section.note-item")) {
      const titleEl = section.querySelector(".title span");
      if (titleEl) {
        const t = titleEl.textContent.trim();
        if (t.length >= 5 && /[一-鿿]{2,}/.test(t) && !this._isGarbageText(t)) {
          items.add(titleEl);
        }
      }
    }
  }

  // ============================================================
  // 兜底
  // ============================================================

  _extractFallback(items) {
    for (const el of document.querySelectorAll(".note-text, .content, .desc")) {
      const t = el.textContent.trim();
      if (
        t.length >= 15 &&
        t.length < 5000 &&
        /[一-鿿]{4,}/.test(t) &&
        !this._isGarbageText(t)
      ) {
        items.add(el);
      }
    }
  }

  // ============================================================
  // 文本提取
  // ============================================================

  getText(el) {
    // 优先从 .content .note-text 提取（评论专用）
    if (el.classList.contains("comment-item")) {
      const textEl = el.querySelector(".content .note-text");
      if (textEl) {
        const t = textEl.textContent.trim();
        return t.length > 500 ? t.substring(0, 500) : t;
      }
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
  // 点击检测（展开评论列表/查看回复）
  // ============================================================

  isCommentClick(e) {
    if (!(e.target instanceof HTMLElement)) return false;
    return (
      e.target.closest(".show-more") ||
      e.target.closest('[class*="reply"]') ||
      (e.target.textContent && /回复/.test(e.target.textContent))
    );
  }

  getClickRescanDelays() {
    return [800, 2000];
  }

  // ============================================================
  // Observer 配置 & Rescan
  // ============================================================

  observerConfig() {
    return { childList: true, subtree: true };
  }

  shouldRescan() {
    // 优先检查评论数量变化（评论延迟加载时快速响应）
    const currentCount = document.querySelectorAll(".comment-item").length;
    if (currentCount > this._lastCommentCount) {
      this._lastCommentCount = currentCount;
      return true;
    }
    this._lastCommentCount = Math.max(this._lastCommentCount, currentCount);

    // 冷却期内不重扫（避免高频触发）
    const now = Date.now();
    if (now - this._lastScanTime < this._cooldownMs) return false;

    // 检查是否有新评论文本
    for (const el of document.querySelectorAll(".comment-item")) {
      const t = this.getText(el);
      if (!t || t.length < 2 || !/[一-鿿]/.test(t)) continue;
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
    // 用 classList.contains 精确匹配类名，避免误伤 with-side-bar 等组合类
    let p = el;
    let i = 0;
    while (p && p !== document.body && i < 20) {
      if (p.classList) {
        if (p.classList.contains('side-bar') || p.classList.contains('sidebar')) return true;
        if (p.classList.contains('header-container')) return true;
      }
      if (p.tagName === 'ASIDE' || p.tagName === 'NAV') return true;
      p = p.parentElement;
      i++;
    }
    return false;
  }

  _shouldSkipElement(el) {
    if (el.nodeType !== 1) return true;
    const txt = el.textContent || "";
    if (this._isSiderOrNav(el)) return true;
    if (this._isGarbageText(txt)) return true;
    // 小红书评论区直接包含头像（.comment-item 天然带 avatar），不在此处过滤

    // 纯操作栏（点赞 收藏 评论 分享）
    const actions = ["赞", "收藏", "分享"];
    if (txt.length < 100 && actions.filter((a) => txt.includes(a)).length >= 2)
      return true;

    // 太短的纯非中文文本
    if (txt.length < 50 && !/[一-鿿]{4,}/.test(txt)) return true;

    return false;
  }

  // ============================================================
  // Debug
  // ============================================================

  dumpComments(elements) {
    console.log("🟢 ========== 小红书 DOM Debug ==========");
    console.log(`URL: ${window.location.href}`);

    const items = document.querySelectorAll(".comment-item");
    console.log(`\n.comment-item 总数: ${items.length}`);
    items.forEach((el, i) => {
      const txt = this.getText(el).slice(0, 80);
      const garbage = this._isGarbageText(txt) ? " 🗑️" : "";
      const sub = el.classList.contains("comment-item-sub") ? " ↳" : "";
      console.log(`  [${i}]${sub}${garbage} "${txt}"`);
    });

    if (!this._isDetailPage()) {
      const posts = document.querySelectorAll("section.note-item .title span");
      console.log(`\nfeed 标题数: ${posts.length}`);
      posts.forEach((el, i) => {
        console.log(`  [${i}] "${el.textContent.trim().slice(0, 80)}"`);
      });
    }

    console.log("🟢 ====================================");
  }
}

// ============================================================
// 平台注册
// ============================================================

const PLATFORM_REGISTRY = [
  { host: "xiaohongshu.com", adapter: XiaohongshuAdapter },
];
