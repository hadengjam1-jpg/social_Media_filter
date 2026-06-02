/**
 * 屏蔽引擎 —— 状态指示器、用户设置、模糊/点击恢复
 */

// ============================================================
// 常量
// ============================================================

const BLUR_CLASS = "sf-blur";

const DIM_NAMES = {
  attack: "人身攻击",
  region: "地域歧视",
  race: "种族歧视",
  gender: "性别对立",
  sarcasm: "阴阳怪气",
};

// ============================================================
// CSS 样式表注入
//
// 注意：Shadow DOM 会隔离 CSS，注入到 document.head 的样式
// 无法影响 Shadow DOM 内部的元素。因此需要两路注入：
//   - document.head（常规元素 / 非 Shadow DOM 平台）
//   - shadowRoot（按需，当元素在 Shadow DOM 内部时）
// ============================================================

let _styleInjected = false;
const _shadowRootsInjected = new WeakSet();

const BLUR_CSS = `
  .${BLUR_CLASS} {
    filter: blur(6px) !important;
    cursor: pointer !important;
    transition: filter 0.2s ease;
  }
  .${BLUR_CLASS}:hover {
    filter: blur(4px) !important;
  }
`;

function _createBlurStyleEl() {
  const style = document.createElement("style");
  style.textContent = BLUR_CSS;
  return style;
}

/** 注入到 document.head（Light DOM 元素用） */
function injectBlurStylesheet() {
  if (_styleInjected) return;
  _styleInjected = true;
  document.head.appendChild(_createBlurStyleEl());
}

/**
 * 注入到指定的 Shadow Root
 * 针对 B站等使用 Shadow DOM 的平台，在首次 blur 时注入
 */
function ensureBlurStylesInShadowRoot(root) {
  if (!(root instanceof ShadowRoot)) return;
  if (_shadowRootsInjected.has(root)) return;
  _shadowRootsInjected.add(root);
  root.appendChild(_createBlurStyleEl());
}

// ============================================================
// 指示器（右下角小圆点）
// ============================================================

let _badgeDot = null;
let _badgeLabel = null;

function createBadge() {
  injectBlurStylesheet();
  const badge = document.createElement("div");
  badge.style.cssText = `
    position:fixed;bottom:20px;right:20px;z-index:999999;
    background:rgba(0,0,0,0.8);color:#fff;padding:6px 12px;
    border-radius:16px;font-size:12px;font-family:monospace;
    pointer-events:none;display:flex;align-items:center;gap:6px;
  `;
  _badgeDot = document.createElement("span");
  _badgeDot.style.cssText =
    "width:8px;height:8px;border-radius:50%;display:inline-block;background:gray;";
  _badgeLabel = document.createElement("span");
  _badgeLabel.textContent = "待命中";

  badge.appendChild(_badgeDot);
  badge.appendChild(_badgeLabel);

  if (document.body) {
    document.body.appendChild(badge);
  } else {
    document.addEventListener("DOMContentLoaded", () =>
      document.body.appendChild(badge)
    );
  }
}

function setBadge(color, text) {
  if (!_badgeDot || !_badgeLabel) return;
  _badgeDot.style.background = color;
  _badgeLabel.textContent = text;
}

// ============================================================
// 设置
// ============================================================

const DEFAULT_SETTINGS = {
  attack: true,
  region: true,
  race: true,
  gender: true,
  sarcasm: false,
  threshold: 0.5,
};

async function loadSettings() {
  try {
    return await chrome.storage.sync.get(DEFAULT_SETTINGS);
  } catch (e) {
    return { ...DEFAULT_SETTINGS };
  }
}

function isToxic(pred, settings) {
  const threshold = settings.threshold ?? 0.5;
  for (const [key, val] of Object.entries(settings)) {
    if (key === "threshold") continue;
    if (val && (pred[key] ?? 0) > threshold) return true;
  }
  return false;
}

function getToxicDims(pred, settings = {}) {
  const threshold = settings.threshold ?? 0.5;
  return Object.keys(DIM_NAMES)
    .filter((k) => (pred[k] ?? 0) > threshold)
    .map((k) => DIM_NAMES[k]);
}

// ============================================================
// 模糊屏蔽
// ============================================================

/**
 * 对评论元素应用模糊屏蔽和点击恢复
 * @param {HTMLElement} el
 * @param {string[]} dimNames 触发的维度名列表
 * @param {WeakSet} approvedSet 已批准集合
 */
function applyBlur(el, dimNames, approvedSet) {
  // 如果元素在 Shadow DOM 内部，确保样式表也被注入到该 shadowRoot
  const root = el.getRootNode();
  if (root instanceof ShadowRoot) {
    ensureBlurStylesInShadowRoot(root);
  }

  el.classList.add(BLUR_CLASS);
  el.title = "检测到: " + dimNames.join("、") + "（点击查看）";
  // 方式3: 元素自身绑 click（bubble 阶段，普通 DOM/非 Shadow DOM 平台直接生效）
  el.addEventListener("click", function handler() {
    _revealBlur(el, approvedSet);
    el.removeEventListener("click", handler);
  });
}

/**
 * 模糊恢复核心逻辑（提取为函数，被三种方式调用）
 */
function _revealBlur(el, approvedSet) {
  if (!el || !el.classList.contains(BLUR_CLASS)) return;
  el.classList.remove(BLUR_CLASS);
  el.title = "";
  el.setAttribute("data-filter-approved", "1");
  approvedSet.add(el);
}

function initBlurRemoval(approvedSet) {
  // 方式1: document 级别的 pointerdown（capture 阶段）
  // pointerdown 是 composed 事件，自动穿透 Shadow DOM
  // capture 阶段在事件下行时触发，不会被任何目标的 stopPropagation 拦截
  document.addEventListener("pointerdown", (e) => {
    const path = e.composedPath ? e.composedPath() : [e.target];
    for (const el of path) {
      if (el instanceof HTMLElement && el.classList.contains(BLUR_CLASS)) {
        _revealBlur(el, approvedSet);
        break;
      }
    }
  }, true); // capture phase

  // 方式2: document 级别的 click（bubble 阶段，普通 DOM 兼容）
  document.addEventListener("click", (e) => {
    const path = e.composedPath ? e.composedPath() : [e.target];
    for (const el of path) {
      if (el instanceof HTMLElement && el.classList.contains(BLUR_CLASS)) {
        _revealBlur(el, approvedSet);
        break;
      }
    }
  });
}

/**
 * 检查元素或其祖先是否已被批准（点击恢复过）
 */
function isApproved(el, approvedSet) {
  if (approvedSet.has(el)) return true;
  let p = el.parentElement;
  for (let i = 0; i < 5 && p; i++) {
    if (approvedSet.has(p) || p.getAttribute("data-filter-approved") === "1") {
      approvedSet.add(el); // 缓存：祖先已批准 → 后代直接标记，避免重复向上查找
      return true;
    }
    p = p.parentElement;
  }
  return false;
}
