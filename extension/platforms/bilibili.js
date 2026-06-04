/**
 * 哔哩哔哩适配器
 *
 * B 站新版评论区使用 Web Components + Declarative Shadow DOM：
 *
 * <div id="commentapp">
 *   <bili-comments lazy-load="true">
 *     #shadow-root (初始为 spinner)
 *       1) spinner-container → loading
 *       2) 懒加载数据后渲染：
 *         div#contents
 *           div#feed
 *             bili-comment-thread-renderer       ← 每个评论线程
 *               #shadow-root
 *                 bili-comment-renderer           ← 单条评论
 *                   #shadow-root
 *                     div#body → div#content
 *                       bili-rich-text
 *                         #shadow-root
 *                           p#contents > span    ← 实际文字
 *                 div#replies
 *                   bili-comment-replies-renderer ← 子回复
 *
 * 提取策略：
 *   1. MutationObserver 监控 bili-comments.shadowRoot
 *   2. 等 #feed 容器出现（评论已加载）
 *   3. querySelectorAll('*') 递归遍历 shadow DOM 找 bili-comment-renderer
 *   4. 通过 renderer.shadowRoot → #body → #content → bili-rich-text → #contents 取文本
 */
class BilibiliAdapter extends PlatformAdapter {
  constructor() {
    super();
    this._seenTexts = new Set();
    this._lastScanTime = 0;
    this._cooldownMs = 1500;
    this._lastCommentCount = 0;
    this._commentsReady = false;
    this._shadowObserver = null;
  }

  name() {
    return "哔哩哔哩";
  }

  _isVideoPage() {
    return /^\/video\/(BV|av|bv)/.test(window.location.pathname);
  }

  // ============================================================
  // 垃圾文本
  // ============================================================

  _isGarbageText(t) {
    const trimmed = t.trim();
    if (!trimmed || trimmed.length < 2) return true;
    const garbage = [
      "加载中", "没有更多", "弹幕列表填充中", "查看历史弹幕",
      "发一个友善的弹幕见证当下", "已关闭弹幕", "发送", "关注",
      "投稿", "下载客户端", "正在玩命加载",
    ];
    return garbage.some((g) => trimmed.includes(g));
  }

  // ============================================================
  // Shadow DOM 递归遍历
  // ============================================================

  _walkForRenderers(root) {
    const results = [];
    const all = root.querySelectorAll('*');
    for (const el of all) {
      if (el.tagName === 'BILI-COMMENT-RENDERER') {
        results.push(el);
      }
      if (el.shadowRoot) {
        results.push(...this._walkForRenderers(el.shadowRoot));
      }
    }
    return results;
  }

  // ============================================================
  // 从 bili-comment-renderer 提取评论文本
  // ============================================================

  _getCommentText(renderer) {
    try {
      const sr = renderer.shadowRoot;
      if (!sr) return null;
      const body = sr.querySelector('#body');
      if (!body) return null;
      const main = body.querySelector('#main');
      if (!main) return null;
      const content = main.querySelector('#content');
      if (!content) return null;
      const richText = content.querySelector('bili-rich-text');
      if (!richText) return null;
      const richSR = richText.shadowRoot;
      if (!richSR) return null;
      const contents = richSR.querySelector('#contents');
      if (!contents) return null;
      const t = contents.textContent.trim();
      return t || null;
    } catch (e) {
      return null;
    }
  }

  // ============================================================
  // 检查评论区是否已加载（#feed 容器出现）
  // ============================================================

  _isFeedReady() {
    const el = document.querySelector('bili-comments');
    if (!el || !el.shadowRoot) return false;
    return !!el.shadowRoot.querySelector('#feed');
  }

  // ============================================================
  // 主入口
  // ============================================================

  extractComments() {
    const items = new Set();

    if (this._isVideoPage()) {
      this._extractComments(items);
      // 只有在 bili-comments 不存在（非视频页/评论区功能不存在）时才用视频标题兜底
      if (items.size === 0 && !document.querySelector('bili-comments')) {
        this._extractVideoInfo(items);
      }
    } else {
      this._extractFeedPosts(items);
    }

    if (items.size === 0) {
      this._extractFallback(items);
    }

    const result = [...items].filter((el) => !this._shouldSkipElement(el));

    this._lastScanTime = Date.now();
    // 同步更新 lastCommentCount（避免观察器/scroll 重复扫描）
    const commentsEl = document.querySelector('bili-comments');
    if (commentsEl && commentsEl.shadowRoot && this._isFeedReady()) {
      this._lastCommentCount = this._walkForRenderers(commentsEl.shadowRoot).length;
    }
    for (const el of result) {
      const key = this.getText(el).substring(0, 80);
      if (key) this._seenTexts.add(key);
    }

    if (result.length > 0) {
      console.log(`[哔哩哔哩] 找到 ${result.length} 条评论`);
    } else {
      console.log("[哔哩哔哩] 提取结果为空");
    }
    return result;
  }

  // ============================================================
  // 评论区提取
  // ============================================================

  _extractComments(items) {
    const commentsEl = document.querySelector('bili-comments');
    if (!commentsEl || !commentsEl.shadowRoot) return;

    if (!this._isFeedReady()) {
      console.log("[哔哩哔哩] 评论区尚未加载");
      return;
    }

    this._commentsReady = true;

    const renderers = this._walkForRenderers(commentsEl.shadowRoot);
    console.log(`[哔哩哔哩] 发现 ${renderers.length} 个 bili-comment-renderer`);

    if (renderers.length === 0) return;

    let extracted = 0;
    for (const renderer of renderers) {
      const hasSR = !!renderer.shadowRoot;
      const text = this._getCommentText(renderer);
      if (text) {
        const t = text.length > 500 ? text.substring(0, 500) : text;
        if (t.length >= 2 && /[一-鿿]/.test(t) && !this._isGarbageText(t)) {
          items.add(renderer);
          extracted++;
        }
      } else {
        console.log(`  renderer[${extracted}] shadowRoot=${hasSR} 文本=null`);
      }
    }

    console.log(`[哔哩哔哩] 提取 ${extracted}/${renderers.length} 条评论`);
  }

  // ============================================================
  // 视频信息 / Feed
  // ============================================================

  _extractVideoInfo(items) {
    const titleEl = document.querySelector(".video-title");
    if (titleEl) {
      const t = titleEl.textContent.trim();
      if (t.length >= 5 && /[一-鿿]{2,}/.test(t) && !this._isGarbageText(t))
        items.add(titleEl);
    }
    const descEl = document.querySelector(".basic-desc-info");
    if (descEl) {
      const t = descEl.textContent.trim();
      if (t.length >= 5 && /[一-鿿]{2,}/.test(t) && !this._isGarbageText(t))
        items.add(descEl);
    }
  }

  _extractFeedPosts(items) {
    for (const card of document.querySelectorAll(".bili-video-card")) {
      const titleEl = card.querySelector(".bili-video-card__info--tit");
      if (titleEl) {
        const t = titleEl.textContent.trim();
        if (t.length >= 5 && /[一-鿿]{2,}/.test(t) && !this._isGarbageText(t))
          items.add(titleEl);
      }
    }
  }

  // ============================================================
  // 兜底
  // ============================================================

  _extractFallback(items) {
    // 从 bili-comments.shadowRoot 兜底提取
    const commentsEl = document.querySelector('bili-comments');
    if (commentsEl && commentsEl.shadowRoot && commentsEl.shadowRoot.querySelector('#feed')) {
      const renderers = this._walkForRenderers(commentsEl.shadowRoot);
      for (const renderer of renderers) {
        const text = this._getCommentText(renderer);
        if (text && text.length >= 10 && /[一-鿿]{4,}/.test(text) && !this._isGarbageText(text)) {
          items.add(renderer);
        }
      }
      if (items.size > 0) return;
    }

    // 通用兜底
    for (const el of document.querySelectorAll(
      ".reply-content, .video-title, .bili-video-card__info--tit, .desc, .basic-desc-info"
    )) {
      const t = el.textContent.trim();
      if (t.length >= 15 && t.length < 5000 &&
        /[一-鿿]{4,}/.test(t) && !this._isGarbageText(t))
        items.add(el);
    }
  }

  // ============================================================
  // 文本提取
  // ============================================================

  getText(el) {
    if (el.tagName === 'BILI-COMMENT-RENDERER') {
      const text = this._getCommentText(el);
      return text ? text.substring(0, 500) : '';
    }
    const t = el.textContent.trim();
    return t.length > 500 ? t.substring(0, 500) : t;
  }

  // ============================================================
  // Force / Reset
  // ============================================================

  forceScan() {
    return this.extractComments();
  }

  reset() {
    this._seenTexts.clear();
    this._lastScanTime = 0;
    this._lastCommentCount = 0;
    this._commentsReady = false;
    if (this._shadowObserver) {
      this._shadowObserver.disconnect();
      this._shadowObserver = null;
    }
    if (this._replyPoller) {
      clearInterval(this._replyPoller);
      this._replyPoller = null;
    }
  }

  // ============================================================
  // 点击检测
  // ============================================================

  isCommentClick(e) {
    if (!(e.target instanceof HTMLElement)) return false;
    // 使用 composedPath 穿透 Shadow DOM，拿到实际点击的元素
    const path = e.composedPath ? e.composedPath() : [e.target];
    for (const el of path) {
      if (el instanceof HTMLElement && el.textContent && /展开|回复|更多/.test(el.textContent)) {
        return true;
      }
    }
    return false;
  }

  getClickRescanDelays() {
    return [400, 1500, 5000];
  }

  // ============================================================
  // Observer & Rescan
  //
  // 核心：观察 bili-comments.shadowRoot 的 DOM 变化，
  // 当 #feed 出现时（评论已加载），触发扫描。
  // ============================================================

  observerConfig() {
    return { childList: true, subtree: true };
  }

  /**
   * 设置 Shadow DOM 观察器
   * main.js 的 MutationObserver 只能观察 light DOM，
   * 而 bili-comments 的内容在 shadowRoot 内，必须单独监听。
   */
  _ensureShadowObserver() {
    if (this._shadowObserver) return;
    const commentsEl = document.querySelector('bili-comments');
    if (!commentsEl || !commentsEl.shadowRoot) return;

    this._shadowObserver = new MutationObserver(() => {
      if (this._isFeedReady() && !this._commentsReady) {
        console.log("[哔哩哔哩] 检测到 #feed 容器，延迟等待 shadow DOM 渲染");
        this._commentsReady = true;
        // #feed 刚出现时嵌套 shadow DOM 可能还没渲染完，延迟 200ms
        setTimeout(() => {
          window.dispatchEvent(new CustomEvent('_bilibili_retry'));
        }, 200);
        // 评论区就绪后启动后台轮询（捕获动态加载的子回复）
        this._startReplyPoller();
      }
    });
    this._shadowObserver.observe(commentsEl.shadowRoot, {
      childList: true,
      subtree: true,
    });
  }

  /**
   * 后台轮询：每 2 秒检查 renderer 数量
   * 用于捕获展开回复后动态加载的子评论
   */
  _startReplyPoller() {
    if (this._replyPoller) return;
    let stableCount = 0;
    this._replyPoller = setInterval(() => {
      const commentsEl = document.querySelector('bili-comments');
      if (!commentsEl || !commentsEl.shadowRoot || !this._isFeedReady()) return;
      const renderers = this._walkForRenderers(commentsEl.shadowRoot);
      const currentCount = renderers.length;
      if (currentCount > this._lastCommentCount) {
        console.log(`[哔哩哔哩] 轮询发现新评论: ${currentCount} (之前 ${this._lastCommentCount})`);
        this._lastCommentCount = currentCount;
        stableCount = 0;
        window.dispatchEvent(new CustomEvent('_bilibili_retry'));
      } else {
        stableCount++;
        // 连续 5 次无变化（10 秒）→ 停止轮询
        if (stableCount >= 5) {
          clearInterval(this._replyPoller);
          this._replyPoller = null;
          console.log("[哔哩哔哩] 轮询停止（评论数稳定）");
        }
      }
    }, 2000);
  }

  shouldRescan(mutations) {
    const now = Date.now();

    // 确保 shadow DOM 观察器已启动
    this._ensureShadowObserver();

    // 首次检测到 bili-comments
    const commentsEl = document.querySelector('bili-comments');
    if (commentsEl && commentsEl.shadowRoot && this._isFeedReady() && !this._commentsReady) {
      this._commentsReady = true;
      console.log("[哔哩哔哩] 评论区已加载");
      this._lastScanTime = now - this._cooldownMs - 1;
      return true;
    }

    // 评论数量变化
    if (commentsEl && commentsEl.shadowRoot && this._isFeedReady()) {
      const renderers = this._walkForRenderers(commentsEl.shadowRoot);
      const currentCount = renderers.length;
      if (currentCount > this._lastCommentCount) {
        this._lastCommentCount = currentCount;
        return true;
      }
      this._lastCommentCount = Math.max(this._lastCommentCount, currentCount);
    }

    if (now - this._lastScanTime < this._cooldownMs) return false;

    // 检查新文本
    if (commentsEl && commentsEl.shadowRoot && this._isFeedReady()) {
      const renderers = this._walkForRenderers(commentsEl.shadowRoot);
      for (const renderer of renderers) {
        const text = this._getCommentText(renderer);
        if (!text || text.length < 2 || !/[一-鿿]/.test(text)) continue;
        if (this._isGarbageText(text)) continue;
        if (!this._seenTexts.has(text.substring(0, 80))) return true;
      }
    }
    return false;
  }

  // ============================================================
  // 元素过滤
  // ============================================================

  _isSiderOrNav(el) {
    let p = el; let i = 0;
    while (p && p !== document.body && i < 20) {
      if (p.classList) {
        if (p.classList.contains("side-bar") || p.classList.contains("sidebar")) return true;
        if (p.classList.contains("header-container") || p.classList.contains("bili-header")) return true;
      }
      if (p.tagName === "ASIDE" || p.tagName === "NAV") return true;
      p = p.parentElement; i++;
    }
    return false;
  }

  _shouldSkipElement(el) {
    if (el.nodeType !== 1) return true;
    if (this._isSiderOrNav(el)) return true;

    const txt = (el.tagName === 'BILI-COMMENT-RENDERER')
      ? (this.getText(el) || '')
      : (el.textContent || '');

    if (this._isGarbageText(txt)) return true;

    const actions = ["赞", "收藏", "分享", "投币"];
    if (txt.length < 100 && actions.filter((a) => txt.includes(a)).length >= 2) return true;
    if (txt.length < 50 && !/[一-鿿]{4,}/.test(txt)) return true;

    return false;
  }

  // ============================================================
  // Debug
  // ============================================================

  dumpComments(elements) {
    console.log("🟢 ========== 哔哩哔哩 Debug ==========");
    console.log(`URL: ${window.location.href}`);

    const commentsEl = document.querySelector('bili-comments');
    if (!commentsEl || !commentsEl.shadowRoot) {
      console.log("bili-comments 未加载或无 shadowRoot");
      console.log("🟢 =================================");
      return;
    }

    const hasFeed = this._isFeedReady();
    console.log(`shadowRoot: ${hasFeed ? '✅ 已加载(#feed)' : '⏳ 加载中(spinner)'}`);

    if (hasFeed) {
      const renderers = this._walkForRenderers(commentsEl.shadowRoot);
      console.log(`\n=== bili-comment-renderer: ${renderers.length} 个 ===`);
      renderers.forEach((el, i) => {
        const txt = this._getCommentText(el) || "(无文本)";
        const hasSR = !!el.shadowRoot;
        console.log(`  [${i}] sr=${hasSR} "${txt.slice(0, 80)}"`);
      });

      const unique = new Set(renderers.map(r => this._getCommentText(r) || '').filter(t => t));
      console.log(`\n=== 去重后: ${unique.size} 种不同文本 ===`);
    }

    console.log("🟢 =================================");
  }
}

// ============================================================
// 平台注册
// ============================================================

const PLATFORM_REGISTRY = [
  { host: "bilibili.com", adapter: BilibiliAdapter },
];
