// ============================================================
// 知乎评论过滤 — content script
// ============================================================

console.log("[言论过滤] 插件已加载");

const API_URL = "http://127.0.0.1:5000/predict";
const BLUR_STYLE = "filter: blur(6px); cursor: pointer;";
const BATCH_SIZE = 20;

const DIM_NAMES = {
  attack: "人身攻击",
  region: "地域歧视",
  race: "种族歧视",
  gender: "性别对立",
  sarcasm: "阴阳怪气",
};

// ============================================================
// 调试指示器
// ============================================================
const badge = document.createElement("div");
badge.style.cssText = `
  position:fixed;bottom:20px;right:20px;z-index:999999;
  background:rgba(0,0,0,0.8);color:#fff;padding:6px 12px;
  border-radius:16px;font-size:12px;font-family:monospace;
  pointer-events:none;display:flex;align-items:center;gap:6px;
`;
const dot = document.createElement("span");
dot.style.cssText = "width:8px;height:8px;border-radius:50%;display:inline-block;background:gray;";
const lbl = document.createElement("span");
lbl.textContent = "待命";
badge.appendChild(dot);
badge.appendChild(lbl);
if (document.body) document.body.appendChild(badge);
else document.addEventListener("DOMContentLoaded", () => document.body.appendChild(badge));

function setBadge(color, text) {
  dot.style.background = color;
  lbl.textContent = text;
}

// ============================================================
// 设置
// ============================================================

async function loadSettings() {
  const defaults = { attack: true, region: true, race: true, gender: true, sarcasm: false };
  try {
    return await chrome.storage.sync.get(defaults);
  } catch (e) {
    return defaults; // 扩展重载后 context 失效，用默认值
  }
}

function isToxic(pred, settings) {
  for (const [key, val] of Object.entries(settings)) {
    if (val && pred[key + "_toxic"]) return true;
  }
  return false;
}

function getToxicDims(pred) {
  return Object.keys(DIM_NAMES)
    .filter((k) => pred[k + "_toxic"])
    .map((k) => DIM_NAMES[k]);
}

// ============================================================
// 评论提取
// ============================================================

function extractComments() {
  const items = new Set();

  // 策略1: TreeWalker 找"赞同"文本（包含匹配）
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
  while (walker.nextNode()) {
    const txt = walker.currentNode.textContent.trim();
    if (txt.includes("赞同") && txt.length <= 6) { // "赞同" 或 "赞同 3" 等短文本
      const card = findCommentCard(walker.currentNode.parentElement, 10);
      if (card) items.add(card);
    }
  }

  // 策略2: button/span 含"赞同"
  if (items.size === 0) {
    for (const el of document.querySelectorAll("button, span, div")) {
      const txt = el.textContent.trim();
      if (txt.includes("赞同") && txt.length <= 6) {
        const card = findCommentCard(el, 10);
        if (card) items.add(card);
      }
    }
  }

  // 策略3: CommentContent — 知乎内嵌评论的关键 class
  for (const el of document.querySelectorAll('[class*="CommentContent"]')) {
    const t = el.textContent.trim();
    if (t.length > 5 && /[一-鿿]/.test(t)) {
      // 往上找包含用户名+文本的完整评论卡片（2-4层）
      let card = el;
      for (let i = 0; i < 4; i++) {
        const pt = card.textContent.trim();
        if (pt.length > 15 && /[一-鿿]{4,}/.test(pt) && card.children.length <= 15) break;
        if (card.parentElement) card = card.parentElement;
      }
      items.add(card);
    }
  }

  // 策略4: 通用容器 class
  for (const el of document.querySelectorAll(
    '[class*="RichContent"], [class*="ContentItem"], [class*="CommentItem"]'
  )) {
    const t = el.textContent.trim();
    if (t.length > 15 && /[一-鿿]{4,}/.test(t) && t.length < 3000) {
      items.add(el);
    }
  }

  // 如果前三策略都没找到，捞含中文的叶子块（命中率低但兜底）
  if (items.size === 0) {
    for (const el of document.querySelectorAll("div")) {
      const t = el.textContent.trim();
      if (t.length > 15 && t.length < 2000 && /[一-鿿]{4,}/.test(t) && el.children.length <= 5 && el.children.length >= 1) {
        if (el.parentElement && el.parentElement.children.length > 1) items.add(el);
      }
    }
  }

  return [...items].filter((el) => !shouldSkipElement(el));
}

function findCommentCard(startEl, maxDepth) {
  let el = startEl;
  for (let i = 0; i < maxDepth; i++) {
    if (!el) break;
    const t = el.textContent.trim();
    // 放宽条件：10 字以上含中文，不要太深的嵌套（子元素≤20）
    if (t.length > 10 && /[一-鿿]{4,}/.test(t) && el.children.length <= 20) return el;
    el = el.parentElement;
  }
  return null;
}

function shouldSkipElement(el) {
  if (el.nodeType !== 1) return false;

  const txt = el.textContent || "";

  // 答主信息区 class
  const skipClasses = [
    "AuthorInfo","authorInfo","MemberInfo","memberInfo",
    "UserInfo","userInfo","ProfileCard","profileCard",
    "AuthorCard","authorCard","CreatorInfo","creatorInfo",
    "AnswerAuthor","answerAuthor",
  ];
  let p = el;
  for (let i = 0; i < 8 && p && p !== document.body; i++) {
    const cls = p.className || "";
    if (typeof cls === "string" && skipClasses.some((sc) => cls.includes(sc))) return true;
    p = p.parentElement;
  }

  // 含头像图片
  if (el.querySelector('img[class*="Avatar"], img[class*="avatar"]')) return true;

  // 关注按钮（短文本 + 关注按钮 = 答主简介）
  if (txt.length < 150) {
    const fb = el.querySelector("button");
    if (fb && /关注/.test(fb.textContent)) return true;
  }

  // 操作栏：同时包含"赞同"和"分享"/"收藏"/"喜欢"/"收起"等
  const actionKeywords = ["分享", "收藏", "喜欢", "收起"];
  if (/赞同/.test(txt) && actionKeywords.filter((k) => txt.includes(k)).length >= 2) {
    return true;
  }

  return false;
}

// ============================================================
// 预测
// ============================================================

async function predict(texts) {
  const res = await fetch(API_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ texts }),
  });
  if (!res.ok) throw new Error("HTTP " + res.status);
  return (await res.json()).results;
}

// ============================================================
// 核心逻辑
// ============================================================

let processed = new WeakSet();
let approved = new WeakSet();
let predicting = false;

function isApproved(el) {
  if (approved.has(el)) return true;
  let p = el.parentElement;
  for (let i = 0; i < 5 && p; i++) {
    if (approved.has(p) || p.getAttribute("data-filter-approved") === "1") return true;
    p = p.parentElement;
  }
  return false;
}

async function processAll(comments) {
  if (predicting) return; // 上一批没跑完就跳过，反正下次还会扫到
  predicting = true;

  try {
    const settings = await loadSettings();
    let totalBlocked = 0;

    // 分批发送
    for (let i = 0; i < comments.length; i += BATCH_SIZE) {
      const batch = comments.slice(i, i + BATCH_SIZE);
      const texts = batch.map((el) => el.textContent.trim().substring(0, 500));

      let results;
      try {
        results = await predict(texts);
      } catch (e) {
        console.log("[言论过滤] API断连:", e.message);
        setBadge("#e74c3c", "API断");
        return;
      }

      results.forEach((pred, j) => {
        const el = batch[j];
        const toxic = isToxic(pred, settings) && !isApproved(el);
        console.log(`  ${toxic ? "🚫" : "✓"} ${pred.text?.substring(0, 50)}`);
        if (toxic) {
          el.style.cssText += BLUR_STYLE;
          el.title = "检测到: " + getToxicDims(pred).join("、") + "（点击查看）";
          el.addEventListener("click", function handler() {
            el.style.filter = "";
            el.title = "";
            el.setAttribute("data-filter-approved", "1");
            approved.add(el);
            el.removeEventListener("click", handler);
          });
          totalBlocked++;
        }
      });
    }

    console.log(`[言论过滤] ✅ 完成: ${comments.length} 条, 🚫屏蔽 ${totalBlocked} 条`);
    setBadge("#2ecc71", `${comments.length}条 🚫${totalBlocked}`);
  } finally {
    predicting = false;
  }
}

async function scanAndProcess() {
  let all = [];
  try {
    all = extractComments();
  } catch (e) {
    console.log("[言论过滤] 提取异常:", e.message);
    setBadge("#e74c3c", "异常");
    return;
  }
  if (all.length === 0) {
    setBadge("#e74c3c", "无评论");
    return;
  }

  // 只取未处理过的
  const fresh = all.filter((el) => !processed.has(el) && !isApproved(el));
  if (fresh.length === 0) {
    setBadge("#95a5a6", `${all.length}条✓`);
    return;
  }

  // 标记为已处理
  fresh.forEach((el) => processed.add(el));

  console.log(`[言论过滤] 🆕 新评论: ${fresh.length} 条 (总共 ${all.length} 条)`);
  fresh.slice(0, 5).forEach((el, i) => {
    console.log(`  [${i}] ${el.textContent.trim().substring(0, 80)}`);
  });
  if (fresh.length > 5) console.log(`  ... 还有 ${fresh.length - 5} 条`);

  setBadge("#f1c40f", `${fresh.length}条处理中`);
  await processAll(fresh);
}

// ============================================================
// 触发时机
// ============================================================

// 首屏
setTimeout(() => scanAndProcess(), 600);
setTimeout(() => scanAndProcess(), 2000);

// DOM 变化 → 处理新增元素（同时监控属性变化，捕获 display 切换）
const mo = new MutationObserver(() => {
  if (mo._t) clearTimeout(mo._t);
  mo._t = setTimeout(() => scanAndProcess(), 500);
});
mo.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["style", "class"] });

// 点击评论按钮 — 强制重扫（内嵌展开的评论区可能只是 display 变化，不是新节点）
let lastCommentClick = 0;
document.addEventListener("click", (e) => {
  const t = e.target;
  if (!(t instanceof HTMLElement)) return;
  const txt = t.textContent.trim();
  if (/\d+\s*条评论/.test(txt) || /^全部评论$/.test(txt) || /^评论$/.test(txt) || /^查看全部/.test(txt) ||
      t.closest('[class*="comment"]') || t.closest('[class*="Comment"]')) {
    const now = Date.now();
    if (now - lastCommentClick < 800) return;
    lastCommentClick = now;

    console.log("[言论过滤] 检测到评论按钮点击，强制重扫");
    // 延迟扫描：评论区展开+异步加载需要时间
    [600, 1500, 3000].forEach((ms) => {
      setTimeout(() => {
        console.log(`[言论过滤] 重扫 (${ms}ms)`);
        forceScan();
      }, ms);
    });
  }
});

// 强制扫描：取 CommentContent 内最深的纯文本子节点
function forceScan() {
  const items = new Set();
  for (const el of document.querySelectorAll('[class*="CommentContent"]')) {
    // 尝试在 CommentContent 内找纯文本叶子节点
    let best = null;
    let bestLen = 0;
    for (const child of el.querySelectorAll("*")) {
      const t = child.textContent.trim();
      // 找含中文最多、子元素最少的那个
      if (t.length > 5 && /[一-鿿]/.test(t) && child.children.length <= 1) {
        if (t.length > bestLen) { best = child; bestLen = t.length; }
      }
    }
    // 如果没找到子节点，用 CommentContent 本身
    const target = best || el;
    if (!shouldSkipElement(target)) items.add(target);
  }
  const all = [...items];
  const fresh = all.filter((el) => !isApproved(el) && !processed.has(el));
  if (fresh.length === 0) { console.log(`[言论过滤] CommentContent 无新评论 (共 ${all.length} 条)`); return; }

  console.log(`[言论过滤] 🆕 CommentContent 新评论: ${fresh.length} 条`);
  fresh.forEach((el) => processed.add(el));
  fresh.slice(0, 3).forEach((el, i) => console.log(`  [${i}] ${el.textContent.trim().substring(0, 80)}`));
  setBadge("#f1c40f", `${fresh.length}条处理中`);
  processAll(fresh);
}

// ============================================================
// 快捷键 (Alt+Shift+F / Alt+Shift+Z 避免浏览器冲突)
// ============================================================
document.addEventListener("keydown", (e) => {
  if (e.altKey && e.shiftKey && e.key === "F") {
    e.preventDefault();
    console.log("[言论过滤] 手动触发扫描");
    scanAndProcess();
  }
  if (e.altKey && e.shiftKey && e.key === "Z") {
    e.preventDefault();
    console.log("[言论过滤] 🔄 清空记录，重新处理");
    processed = new WeakSet();
    scanAndProcess();
  }
  if (e.altKey && e.shiftKey && e.key === "X") {
    e.preventDefault();
    dumpComments();
  }
});

// ============================================================
// 收集模式：导出所有评论到控制台，复制粘贴到 Excel 即可
// ============================================================
function dumpComments() {
  let all = [];
  try { all = extractComments(); } catch (e) { return; }
  console.log(`========== 导出 ${all.length} 条评论 (Ctrl+A 全选 → 复制 → 粘贴到 Excel) ==========`);
  all.forEach((el, i) => {
    const t = el.textContent.trim().replace(/\t/g, " ").replace(/\n/g, " ");
    console.log(`${t}\t0\t0\t0\t0\t0`);
  });
  console.log(`========== 共 ${all.length} 条 ==========`);
}
