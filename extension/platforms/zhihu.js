/**
 * 知乎适配器
 *
 * DOM 提取策略（按优先级）：
 *   1. TreeWalker 找"赞同"文本 → 向上找评论卡片
 *   2. button/span 含"赞同" → 向上找评论卡片
 *   3. [class*="CommentContent"] → 评论区核心（精确命中）
 *   4. 通用容器 class （RichContent / ContentItem / CommentItem）
 *   5. 兜底：含中文的叶子 div
 */
class ZhihuAdapter extends PlatformAdapter {
  name() {
    return "知乎";
  }

  // ============================================================
  // 评论提取（主入口）
  // ============================================================

  extractComments() {
    const items = new Set();

    // 策略1: TreeWalker 找"赞同"文本
    const walker = document.createTreeWalker(
      document.body,
      NodeFilter.SHOW_TEXT,
      null
    );
    while (walker.nextNode()) {
      const txt = walker.currentNode.textContent.trim();
      if (txt.includes("赞同") && txt.length <= 6) {
        const card = this._findCommentCard(
          walker.currentNode.parentElement,
          10
        );
        if (card) items.add(card);
      }
    }

    // 策略2: button/span 含"赞同"
    if (items.size === 0) {
      for (const el of document.querySelectorAll("button, span")) {
        const txt = el.textContent.trim();
        if (txt.includes("赞同") && txt.length <= 6) {
          const card = this._findCommentCard(el, 10);
          if (card) items.add(card);
        }
      }
    }

    // 策略3: CommentContent
    for (const el of document.querySelectorAll('[class*="CommentContent"]')) {
      const t = el.textContent.trim();
      if (t.length > 0 && /[一-鿿]/.test(t)) {
        let card = el;
        for (let i = 0; i < 4; i++) {
          const pt = card.textContent.trim();
          if (
            pt.length > 15 &&
            /[一-鿿]{4,}/.test(pt) &&
            card.children.length <= 15
          )
            break;
          if (card.parentElement) card = card.parentElement;
        }
        items.add(card);
      }
    }

    // 策略4: 通用容器 class
    for (const el of document.querySelectorAll(
      '[class*="RichContent"], [class*="ContentItem"], [class*="CommentItem"], [class*="ReplyContent"], [class*="SubComment"], [class*="ReplyItem"]'
    )) {
      const t = el.textContent.trim();
      if (t.length > 15 && /[一-鿿]{4,}/.test(t) && t.length < 3000) {
        items.add(el);
      }
    }

    // 策略5: 兜底 —— 含中文的叶子 div
    if (items.size === 0) {
      for (const el of document.querySelectorAll("div")) {
        const t = el.textContent.trim();
        if (
          t.length > 15 &&
          t.length < 2000 &&
          /[一-鿿]{4,}/.test(t) &&
          el.children.length <= 5 &&
          el.children.length >= 1
        ) {
          if (el.parentElement && el.parentElement.children.length > 1)
            items.add(el);
        }
      }
    }

    return [...items].filter((el) => !this._shouldSkipElement(el));
  }

  // ============================================================
  // 强力扫描（评论区按钮点击后使用）
  // ============================================================

  forceScan() {
    const items = new Set();
    for (const el of document.querySelectorAll('[class*="CommentContent"]')) {
      // 找 CommentContent 内最深的纯文本叶子节点
      let best = null;
      let bestLen = 0;
      for (const child of el.querySelectorAll("*")) {
        const t = child.textContent.trim();
        if (t.length > 5 && /[一-鿿]/.test(t) && child.children.length <= 1) {
          if (t.length > bestLen) {
            best = child;
            bestLen = t.length;
          }
        }
      }
      const target = best || el;
      if (!this._shouldSkipElement(target)) items.add(target);
    }
    return [...items];
  }

  // ============================================================
  // 点击检测
  // ============================================================

  isCommentClick(e) {
    if (!(e.target instanceof HTMLElement)) return false;
    const txt = e.target.textContent.trim();
    if (
      /\d+\s*条评论/.test(txt) ||
      /^全部评论$/.test(txt) ||
      /^评论$/.test(txt) ||
      /^查看全部/.test(txt) ||
      /\d+\s*条回复/.test(txt) ||
      /阅读全文/.test(txt) ||
      e.target.closest('[class*="comment"]') ||
      e.target.closest('[class*="Comment"]')
    ) {
      return true;
    }
    return false;
  }

  // ============================================================
  // 内部：卡片查找
  // ============================================================

  _findCommentCard(startEl, maxDepth) {
    let el = startEl;
    for (let i = 0; i < maxDepth; i++) {
      if (!el) break;
      const t = el.textContent.trim();
      if (t.length > 10 && /[一-鿿]{4,}/.test(t) && el.children.length <= 20)
        return el;
      el = el.parentElement;
    }
    return null;
  }

  // ============================================================
  // 内部：应跳过的元素（答主信息、头像、操作栏等）
  // ============================================================

  _shouldSkipElement(el) {
    if (el.nodeType !== 1) return false;
    const txt = el.textContent || "";

    // 答主信息区 class
    const skipClasses = [
      "AuthorInfo",
      "authorInfo",
      "MemberInfo",
      "memberInfo",
      "UserInfo",
      "userInfo",
      "ProfileCard",
      "profileCard",
      "AuthorCard",
      "authorCard",
      "CreatorInfo",
      "creatorInfo",
      "AnswerAuthor",
      "answerAuthor",
    ];
    let p = el;
    for (let i = 0; i < 8 && p && p !== document.body; i++) {
      const cls = p.className || "";
      if (
        typeof cls === "string" &&
        skipClasses.some((sc) => cls.includes(sc))
      )
        return true;
      p = p.parentElement;
    }

    // 含头像图片
    if (
      el.querySelector(
        'img[class*="Avatar"], img[class*="avatar"]'
      )
    )
      return true;

    // 关注按钮
    if (txt.length < 150) {
      const fb = el.querySelector("button");
      if (fb && /关注/.test(fb.textContent)) return true;
    }

    // 操作栏：同时包含"赞同"和"分享"/"收藏"/"喜欢"/"收起"
    const actionKeywords = ["分享", "收藏", "喜欢", "收起"];
    if (
      /赞同/.test(txt) &&
      actionKeywords.filter((k) => txt.includes(k)).length >= 2
    ) {
      return true;
    }

    return false;
  }
}

// ============================================================
// 平台注册（每个适配器自行注册自己）
// ============================================================

const PLATFORM_REGISTRY = [
  { host: "zhihu.com", adapter: ZhihuAdapter },
];
