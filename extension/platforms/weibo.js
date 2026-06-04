/**
 * 微博适配器
 *
 * DOM 结构（2026年6月版）：
 *   - 帖子在 vue-recycle-scroller 虚拟滚动器中
 *   - 每条帖子 = article._wrap_m3n8j_2
 *   - 正文容器 = div._wbtext_velez_14（最精确的选择器）
 *   - 评论区不在首页 feed 中，需要点开详情页/浮层
 *
 * 提取策略：
 *   1. <article> → .wbpro-feed-content → ._wbtext_velez_14（正文精确提取）
 *   2. <article> 自身的 textContent 兜底
 *   3. 评论区选择器（详情页/浮层）
 *   4. 通用 div 兜底
 */
class WeiboAdapter extends PlatformAdapter {
  constructor() {
    super();
    this._seenTexts = new Set();
    this._lastScanTime = 0;
    this._cooldownMs = 3000;
  }

  name() {
    return "微博";
  }

  _isDetailPage() {
    return /^\/[0-9]+\/[0-9a-zA-Z]+/.test(window.location.pathname);
  }

  // ============================================================
  // 已知非帖子文本
  // ============================================================

  _isGarbageText(t) {
    // 这些文本出现在非帖子区域（登录/视频降级/导航）
    // 注意：不要加"微博"、"推荐"、"热门"等词，它们会出现在真实帖子中
    const garbage = [
      "您的浏览器不支持内嵌视频",
      "Video Player is loading",
      "当前时间",
      "Duration",
      "登录/注册",
      "登录注册",
      "随时随地发现新鲜事",
      "搜索微博",
      "抱歉，该昵称目前不存在",
      "加载中",
      "没有更多了",
      "内容声明",
      "全部原创视频",
      "高级搜索",
      "首页全部",
      "特别关注",
      "好友圈",
      "自定义分组",
      "悄悄关注",
      "表情图片视频话题头条文章",
    ];
    return garbage.some((g) => t.includes(g));
  }

  // ============================================================
  // 评论提取（主入口）
  // ============================================================

  extractComments() {
    const items = new Set();

    // ---- 策略1: <article> 帖子 ----
    for (const el of document.querySelectorAll("article")) {
      // 跳过侧边栏/导航里的 article
      if (this._isSiderOrNav(el)) continue;

      const fullText = el.textContent.trim();
      if (this._isGarbageText(fullText)) continue;

      // 尝试从文章中找到正文容器
      const contentEl = this._findPostContent(el);
      if (contentEl) {
        const t = contentEl.textContent.trim();
        // 必须有实质中文内容
        if (t.length >= 5 && /[一-鿿]{2,}/.test(t) && !this._isGarbageText(t)) {
          items.add(contentEl);
        }
      }
    }

    // ---- 策略2: 评论区（详情页/浮层） ----
    if (this._isDetailPage() || items.size > 0) {
      // 微博新版评论区：
      //   div.item1in > div.con1 > div.text ← 用户名 + 评论正文（不含头像/按钮）
      //   div.item2   > div.con2 > div.text ← 回复正文
      for (const sel of [
        '.con1 .text',
        '.con2 .text',
        '[class*="con1"] .text',
        '[class*="con2"] .text',
        '[class*="item1in"]',
        '[class*="con1"]',
      ]) {
        for (const el of document.querySelectorAll(sel)) {
          const t = el.textContent.trim();
          if (t.length > 3 && /[一-鿿]/.test(t) && t.length < 3000) {
            if (!this._isSiderOrNav(el)) items.add(el);
          }
        }
      }
    }

    // ---- 策略3: 兜底 ----
    if (items.size === 0) {
      for (const el of document.querySelectorAll("div")) {
        const t = el.textContent.trim();
        if (
          t.length >= 15 &&
          t.length < 5000 &&
          /[一-鿿]{4,}/.test(t) &&
          el.children.length >= 2 &&
          el.children.length <= 20
        ) {
          if (!this._isSiderOrNav(el) && !this._isGarbageText(t)) {
            items.add(el);
          }
        }
      }
    }

    const result = [...items].filter((el) => !this._shouldSkipElement(el));

    // 记录已见文本（供 shouldRescan 去重）
    this._lastScanTime = Date.now();
    for (const el of result) {
      const key = el.textContent.trim().substring(0, 80);
      if (key) this._seenTexts.add(key);
    }

    if (result.length > 0) {
      console.log(`[微博] extractComments: 找到 ${result.length} 条`);
    } else {
      console.log("[微博] extractComments: 未找到帖子（可能还没有加载）");
    }
    return result;
  }

  // ============================================================
  // 从 <article> 中找到真正的帖子正文元素
  // ============================================================

  _findPostContent(article) {
    // 首选：已知的微博正文容器
    for (const sel of [
      '._wbtext_velez_14',
      '[class*="_wbtext_"]',
      '[class*="wbpro-feed-ogText"]',
      '[class*="ogText"]',
      '[class*="WB_text"]',
      '[class*="WBText"]',
      '[class*="detail_wbtext"]',
      '[class*="weibo_text"]',
      '[class*="weiboText"]',
    ]) {
      const el = article.querySelector(sel);
      if (el) {
        const t = el.textContent.trim();
        if (t.length >= 5 && /[一-鿿]{2,}/.test(t) && !this._isGarbageText(t)) {
          return el;
        }
      }
    }

    // 次选：找 feed 内容区（含较长中文文本的子元素）
    const feedContent = article.querySelector('[class*="feed-content"], [class*="wbpro-feed-content"]');
    if (feedContent) {
      let best = null;
      let bestLen = 0;
      for (const el of feedContent.querySelectorAll("div, span, p")) {
        const t = el.textContent.trim();
        if (
          t.length >= 8 &&
          /[一-鿿]{2,}/.test(t) &&
          t.length < 2000 &&
          !this._isGarbageText(t) &&
          el.children.length <= 3
        ) {
          if (t.length > bestLen) {
            best = el;
            bestLen = t.length;
          }
        }
      }
      if (best) return best;
    }

    // 兜底：找 article 下有较长中文文本且 children 较少的子元素
    let best = null;
    let bestLen = 0;
    for (const el of article.querySelectorAll("div, span, p, section")) {
      const t = el.textContent.trim();
      if (
        t.length >= 8 &&
        /[一-鿿]{2,}/.test(t) &&
        t.length < 2000 &&
        !this._isGarbageText(t) &&
        el.children.length <= 5
      ) {
        if (t.length > bestLen) {
          best = el;
          bestLen = t.length;
        }
      }
    }
    if (best) return best;

    // 极端兜底：article 本身
    const t = article.textContent.trim();
    if (t.length >= 15 && /[一-鿿]{4,}/.test(t) && !this._isGarbageText(t)) {
      return article;
    }

    return null;
  }

  // ============================================================
  // 获取文本（只取正文，不要操作栏/作者信息）
  // ============================================================

  getText(el) {
    const t = el.textContent.trim();
    return t.length > 500 ? t.substring(0, 500) : t;
  }

  // ============================================================
  // 强力扫描
  // ============================================================

  forceScan() {
    return this.extractComments();
  }

  // 重置内部状态
  reset() {
    this._seenTexts.clear();
    this._lastScanTime = 0;
  }

  // ============================================================
  // 点击检测
  // ============================================================

  isCommentClick(e) {
    if (!(e.target instanceof HTMLElement)) return false;
    return (
      e.target.closest('[title="评论"]') ||
      e.target.closest('[class*="woo-font--comment"]') ||
      e.target.closest('[action-type="comment"]') ||
      e.target.closest('[action-type="reply"]') ||
      e.target.closest('[class*="woo-like"]')
    );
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

    // 1. 检查新帖子
    for (const article of document.querySelectorAll("article")) {
      if (this._isSiderOrNav(article)) continue;

      const contentEl = this._findPostContent(article);
      if (!contentEl) continue;

      const t = contentEl.textContent.trim();
      if (!t || t.length < 10 || !/[一-鿿]{2,}/.test(t)) continue;
      if (this._isGarbageText(t)) continue;

      const key = t.substring(0, 80);
      if (!this._seenTexts.has(key)) return true;
    }

    // 2. 检查新评论（详情页点击"加载更多/更多评论"时新增）
    for (const el of document.querySelectorAll(
      '.con1 .text, .con2 .text, [class*="con1"] .text, [class*="con2"] .text'
    )) {
      const t = el.textContent.trim();
      if (!t || t.length < 5 || !/[一-鿿]{2,}/.test(t)) continue;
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
    // 注意：不要加 [class*="woo-panel"] —— article 本身也带 woo-panel-main！
    return !!el.closest(
      '[class*="_side_"], [class*="_nav_"], ' +
        '[class*="sidebar"], [class*="Sidebar"], [class*="trends"], [class*="Trends"], ' +
        '[class*="_hot_"], [class*="_Hot_"], [class*="woo-tabs"], ' +
        'aside, nav'
    );
  }

  _shouldSkipElement(el) {
    if (el.nodeType !== 1) return true;
    const txt = el.textContent || "";
    if (this._isSiderOrNav(el)) return true;
    if (this._isGarbageText(txt)) return true;
    if (el.querySelector('img[class*="avatar"], img[class*="Avatar"]')) return true;

    // 纯操作栏（转发 评论 赞 聚集）
    const actions = ["转发", "收藏", "赞"];
    if (txt.length < 200 && actions.filter((a) => txt.includes(a)).length >= 2) return true;

    if (txt.length < 50 && !/[一-鿿]{4,}/.test(txt)) return true;
    return false;
  }

  // ============================================================
  // Debug（Alt+Shift+X）
  // ============================================================

  dumpComments(elements) {
    console.log("🟢 ========== 微博 DOM Debug ==========");
    console.log(`URL: ${window.location.href}`);

    const articles = document.querySelectorAll("article");
    console.log(`\n<article> 总数: ${articles.length}`);
    articles.forEach((el, i) => {
      const txt = el.textContent.trim().slice(0, 100);
      const garbage = this._isGarbageText(txt) ? " 🗑️" : "";
      const content = el.querySelector('._wbtext_velez_14, [class*="_wbtext_"]');
      const hasContent = content ? ` ✅有正文: "${content.textContent.trim().slice(0, 60)}"` : "";
      console.log(`  [${i}]${garbage}${hasContent}`);
      if (!hasContent) console.log(`        full: "${txt}"`);
    });

    console.log("🟢 ====================================");
  }
}

// ============================================================
// 平台注册
// ============================================================

const PLATFORM_REGISTRY = [
  { host: "weibo.com", adapter: WeiboAdapter },
];
